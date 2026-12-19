import argparse
import json
import random
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from tensorflow import keras

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
AUTOTUNE = tf.data.AUTOTUNE


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data/birds/images"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/birds/resultados"))
    parser.add_argument("--image-size", type=int, default=160)
    parser.add_argument("--extract-batch-size", type=int, default=64)
    parser.add_argument("--head-batch-size", type=int, default=256)
    parser.add_argument("--epochs", type=int, default=150)
    parser.add_argument("--max-classes", type=int, default=None)
    parser.add_argument("--max-per-class", type=int, default=None)
    parser.add_argument("--augment-copies", type=int, default=0)
    parser.add_argument("--no-augment", action="store_true")
    parser.add_argument("--no-evaluate-degraded", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--force-extract", action="store_true")
    return parser.parse_args()


def image_files(directory):
    if not directory.exists():
        return []
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)


def select_classes(data_dir, max_classes, seed):
    split_dirs = [data_dir / split for split in ["train", "validation", "test"]]
    class_sets = []
    counts = {}
    for split_dir in split_dirs:
        classes = {path.name for path in split_dir.iterdir() if path.is_dir()} if split_dir.exists() else set()
        class_sets.append(classes)
    common = sorted(set.intersection(*class_sets)) if class_sets else []
    common = [
        class_name
        for class_name in common
        if all(image_files(data_dir / split / class_name) for split in ["train", "validation", "test"])
    ]
    for class_name in common:
        counts[class_name] = len(image_files(data_dir / "train" / class_name))
    if max_classes is not None and len(common) > max_classes:
        rng = random.Random(seed)
        candidates = sorted(common, key=lambda name: (-counts[name], name))
        shortlist = candidates[: max_classes * 2]
        rng.shuffle(shortlist)
        common = sorted(shortlist[:max_classes])
    return common, counts


def gather_samples(data_dir, split, class_names, max_per_class, seed):
    samples = []
    for class_index, class_name in enumerate(class_names):
        files = image_files(data_dir / split / class_name)
        if max_per_class is not None and len(files) > max_per_class:
            rng = random.Random(seed + class_index + {"train": 0, "validation": 10000, "test": 20000}[split])
            files = sorted(rng.sample(files, max_per_class))
        samples.extend((str(path), class_index) for path in files)
    return samples


def decode_and_resize(path, label, image_size):
    image = tf.io.read_file(path)
    image = tf.image.decode_image(image, channels=3, expand_animations=False, dtype=tf.uint8)
    image.set_shape([None, None, 3])
    image = tf.image.resize(image, [image_size, image_size], antialias=True)
    image = tf.cast(image, tf.float32)
    return image, label


def jpeg_compress(image, quality):
    image = tf.clip_by_value(image, 0.0, 255.0) / 255.0
    return tf.image.adjust_jpeg_quality(image, quality) * 255.0


def random_low_resolution(image, image_size):
    scale = tf.random.uniform([], 0.35, 0.85)
    small_size = tf.maximum(24, tf.cast(tf.round(image_size * scale), tf.int32))
    image = tf.image.resize(image, [small_size, small_size], method="bilinear")
    return tf.image.resize(image, [image_size, image_size], method="bilinear")


def augment_image(image, image_size):
    image = tf.image.random_flip_left_right(image)
    image = tf.cond(
        tf.random.uniform([]) < 0.70,
        lambda: random_low_resolution(image, image_size),
        lambda: image,
    )
    image = tf.image.random_brightness(image, 18.0)
    image = tf.image.random_contrast(image, 0.75, 1.25)
    quality = tf.random.uniform([], 25, 91, dtype=tf.int32)
    image = tf.cond(
        tf.random.uniform([]) < 0.65,
        lambda: jpeg_compress(image, quality),
        lambda: image,
    )

    def add_noise(value):
        stddev = tf.random.uniform([], 1.0, 8.0)
        return value + tf.random.normal(tf.shape(value), stddev=stddev)

    image = tf.cond(tf.random.uniform([]) < 0.50, lambda: add_noise(image), lambda: image)
    image = tf.clip_by_value(image, 0.0, 255.0)
    return tf.ensure_shape(image, [image_size, image_size, 3])


def fixed_degradation(image, image_size):
    small_size = max(24, int(round(image_size * 0.55)))
    image = tf.image.resize(image, [small_size, small_size], method="bilinear")
    image = tf.image.resize(image, [image_size, image_size], method="bilinear")
    image = tf.image.adjust_contrast(image, 0.90)
    image = jpeg_compress(image, 55)
    image = tf.clip_by_value(image, 0.0, 255.0)
    return tf.ensure_shape(image, [image_size, image_size, 3])


def make_dataset(samples, image_size, batch_size, preprocess_input, degradation="none"):
    paths = [sample[0] for sample in samples]
    labels = [sample[1] for sample in samples]
    dataset = tf.data.Dataset.from_tensor_slices((paths, labels))
    dataset = dataset.map(lambda path, label: decode_and_resize(path, label, image_size), num_parallel_calls=AUTOTUNE)
    if degradation == "random":
        dataset = dataset.map(lambda image, label: (augment_image(image, image_size), label), num_parallel_calls=AUTOTUNE)
    elif degradation == "fixed":
        dataset = dataset.map(lambda image, label: (fixed_degradation(image, image_size), label), num_parallel_calls=AUTOTUNE)
    elif degradation != "none":
        raise ValueError(f"Degradación no reconocida: {degradation}")
    dataset = dataset.map(lambda image, label: (preprocess_input(image), label), num_parallel_calls=AUTOTUNE)
    return dataset.batch(batch_size).prefetch(AUTOTUNE)


def create_backbone(image_size):
    backbone = keras.applications.MobileNetV3Small(
        include_top=False,
        weights="imagenet",
        pooling="avg",
        input_shape=(image_size, image_size, 3),
    )
    backbone.trainable = False
    return backbone, keras.applications.mobilenet_v3.preprocess_input


def extract_features(samples, split, backbone, preprocess_input, args, degradation="none"):
    if not samples:
        return (
            np.empty((0, backbone.output_shape[-1]), dtype=np.float32),
            np.empty((0,), dtype=np.int64),
            np.empty((0,), dtype=np.str_),
        )
    repetitions = 1 + (args.augment_copies if split == "train" and degradation == "random" else 0)
    all_features = []
    all_labels = []
    all_paths = []
    for repetition in range(repetitions):
        dataset = make_dataset(samples, args.image_size, args.extract_batch_size, preprocess_input, degradation=degradation)
        features = []
        labels = []
        total_batches = int(np.ceil(len(samples) / args.extract_batch_size))
        started = time.time()
        for batch_number, (images, batch_labels) in enumerate(dataset, start=1):
            batch_features = backbone(images, training=False).numpy()
            features.append(batch_features)
            labels.append(batch_labels.numpy())
            if batch_number % 50 == 0 or batch_number == total_batches:
                print(
                    f"extracción {split}/{degradation} copia {repetition}: lote {batch_number}/{total_batches} "
                    f"({time.time() - started:.1f}s)",
                    flush=True,
                )
        all_features.append(np.concatenate(features, axis=0))
        all_labels.append(np.concatenate(labels, axis=0))
        all_paths.extend(sample[0] for sample in samples)
    return (
        np.concatenate(all_features, axis=0).astype(np.float32),
        np.concatenate(all_labels, axis=0).astype(np.int64),
        np.array(all_paths),
    )


def cache_fingerprint(samples_by_split, class_names, args):
    return {
        "class_names": class_names,
        "counts": {split: len(samples) for split, samples in samples_by_split.items()},
        "image_size": args.image_size,
        "augment_copies": args.augment_copies,
        "train_augmentation": "none" if args.no_augment else "low_quality_v1",
        "evaluate_degraded": not args.no_evaluate_degraded,
        "backbone": "MobileNetV3Small",
    }


def load_or_extract_embeddings(samples_by_split, class_names, backbone, preprocess_input, args):
    args.output_dir.mkdir(parents=True, exist_ok=True)
    suffix = "clean" if args.no_augment else "lowq"
    cache_path = args.output_dir / f"embeddings_mobilenetv3small_{args.image_size}_{suffix}.npz"
    fingerprint = cache_fingerprint(samples_by_split, class_names, args)
    base_splits = ["train", "validation", "test"]
    degraded_splits = ["validation_degraded", "test_degraded"] if not args.no_evaluate_degraded else []
    cached_splits = base_splits + degraded_splits
    if cache_path.exists() and not args.force_extract:
        cached = np.load(cache_path, allow_pickle=False)
        cached_fingerprint = json.loads(str(cached["fingerprint"]))
        if cached_fingerprint == fingerprint and all(f"x_{split}" in cached for split in cached_splits):
            print(f"Usando embeddings cacheados: {cache_path}", flush=True)
            return {
                split: (cached[f"x_{split}"], cached[f"y_{split}"], cached[f"paths_{split}"].astype(str))
                for split in cached_splits
            }
        print("La caché de embeddings no coincide con el dataset actual; se recalculará.", flush=True)

    extracted = {}
    train_degradation = "none" if args.no_augment else "random"
    print(f"Extrayendo embeddings de train ({train_degradation})...", flush=True)
    extracted["train"] = extract_features(
        samples_by_split["train"], "train", backbone, preprocess_input, args, degradation=train_degradation
    )
    for split in ["validation", "test"]:
        print(f"Extrayendo embeddings de {split}...", flush=True)
        extracted[split] = extract_features(samples_by_split[split], split, backbone, preprocess_input, args)
    if not args.no_evaluate_degraded:
        for split in ["validation", "test"]:
            degraded_name = f"{split}_degraded"
            print(f"Extrayendo embeddings degradados de {split}...", flush=True)
            extracted[degraded_name] = extract_features(
                samples_by_split[split], split, backbone, preprocess_input, args, degradation="fixed"
            )

    arrays = {"fingerprint": json.dumps(fingerprint)}
    for split, (features, labels, paths) in extracted.items():
        arrays[f"x_{split}"] = features
        arrays[f"y_{split}"] = labels
        arrays[f"paths_{split}"] = paths
    np.savez_compressed(cache_path, **arrays)
    print(f"Embeddings guardados en {cache_path}", flush=True)
    return extracted


def build_classifier(input_dim, num_classes):
    top_k = min(5, num_classes)
    inputs = keras.Input(shape=(input_dim,))
    x = keras.layers.Dropout(0.35)(inputs)
    outputs = keras.layers.Dense(
        num_classes,
        activation="softmax",
        kernel_regularizer=keras.regularizers.l2(1e-4),
    )(x)
    model = keras.Model(inputs, outputs)
    model.compile(
        optimizer=keras.optimizers.AdamW(learning_rate=1e-3, weight_decay=1e-4),
        loss="sparse_categorical_crossentropy",
        metrics=[
            keras.metrics.SparseCategoricalAccuracy(name="accuracy"),
            keras.metrics.SparseTopKCategoricalAccuracy(k=top_k, name="top5_accuracy"),
        ],
    )
    return model


def top_k_accuracy(probabilities, y_true, k=5):
    top = np.argpartition(-probabilities, kth=k - 1, axis=1)[:, :k]
    return float(np.mean([label in row for label, row in zip(y_true, top)]))


def plot_history(history, output_dir):
    metrics_dir = output_dir / "metricas"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    figure, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    axes[0].plot(history.history["loss"], label="train")
    axes[0].plot(history.history["val_loss"], label="validation")
    axes[0].set_title("Pérdida")
    axes[0].set_xlabel("Época")
    axes[0].legend()
    axes[1].plot(history.history["accuracy"], label="train")
    axes[1].plot(history.history["val_accuracy"], label="validation")
    if "val_top5_accuracy" in history.history:
        axes[1].plot(history.history["val_top5_accuracy"], label="validation top-5", linestyle="--")
    axes[1].set_title("Accuracy")
    axes[1].set_xlabel("Época")
    axes[1].legend()
    figure.tight_layout()
    figure.savefig(metrics_dir / "curvas_entrenamiento.png", dpi=160)
    plt.close(figure)


def plot_split_comparison(metrics, output_dir):
    metrics_dir = output_dir / "metricas"
    splits = ["train", "validation", "test"]
    values = [metrics[f"{split}_accuracy"] for split in splits]
    figure, axis = plt.subplots(figsize=(7, 4.5))
    bars = axis.bar(splits, values, color=["#4c78a8", "#f58518", "#54a24b"])
    axis.set_ylim(0, 1)
    axis.set_ylabel("Accuracy")
    axis.set_title("Comparación train / validation / test")
    for bar, value in zip(bars, values):
        axis.text(bar.get_x() + bar.get_width() / 2, value + 0.01, f"{value:.1%}", ha="center")
    figure.tight_layout()
    figure.savefig(metrics_dir / "comparacion_splits.png", dpi=160)
    plt.close(figure)


def plot_confusion_subset(cm, class_names, output_dir, max_classes=40):
    metrics_dir = output_dir / "metricas"
    errors = cm.sum(axis=1) - np.diag(cm)
    selected = np.argsort(errors)[-max_classes:]
    subset = cm[np.ix_(selected, selected)]
    normalized = subset / np.maximum(subset.sum(axis=1, keepdims=True), 1)
    figure, axis = plt.subplots(figsize=(14, 12))
    image = axis.imshow(normalized, cmap="viridis", vmin=0, vmax=1)
    labels = [class_names[index] for index in selected]
    axis.set_xticks(range(len(labels)), labels, rotation=90, fontsize=6)
    axis.set_yticks(range(len(labels)), labels, fontsize=6)
    axis.set_title("Matriz de confusión normalizada: clases con más errores")
    axis.set_xlabel("Predicción")
    axis.set_ylabel("Clase real")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(metrics_dir / "matriz_confusion_top_errores.png", dpi=180)
    plt.close(figure)


def plot_prediction_examples(paths, y_true, y_pred, probabilities, class_names, output_dir, correct, seed):
    metrics_dir = output_dir / "metricas"
    matches = y_pred == y_true
    indices = np.where(matches if correct else ~matches)[0]
    if len(indices) == 0:
        return
    rng = random.Random(seed)
    selected = rng.sample(list(indices), min(8, len(indices)))
    figure, axes = plt.subplots(2, 4, figsize=(14, 7))
    for axis, index in zip(axes.flat, selected):
        try:
            image = plt.imread(paths[index])
            axis.imshow(image)
        except Exception:
            axis.text(0.5, 0.5, "No se pudo leer", ha="center", va="center")
        confidence = probabilities[index, y_pred[index]]
        axis.set_title(
            f"real: {class_names[y_true[index]]}\npred: {class_names[y_pred[index]]} ({confidence:.2f})",
            fontsize=7,
        )
        axis.axis("off")
    figure.suptitle("Ejemplos correctos" if correct else "Ejemplos incorrectos")
    figure.tight_layout()
    figure.savefig(metrics_dir / ("ejemplos_correctos.png" if correct else "ejemplos_incorrectos.png"), dpi=160)
    plt.close(figure)


def evaluate_and_save(head, embeddings, class_names, history, args):
    metrics_dir = args.output_dir / "metricas"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    x_train, y_train, _ = embeddings["train"]
    x_validation, y_validation, _ = embeddings["validation"]
    x_test, y_test, test_paths = embeddings["test"]

    train_loss, train_accuracy, train_top5 = head.evaluate(x_train, y_train, batch_size=512, verbose=0)
    validation_loss, validation_accuracy, validation_top5 = head.evaluate(x_validation, y_validation, batch_size=512, verbose=0)
    test_loss, test_accuracy, test_top5 = head.evaluate(x_test, y_test, batch_size=512, verbose=0)
    probabilities = head.predict(x_test, batch_size=512, verbose=0)
    y_pred = probabilities.argmax(axis=1)

    report = classification_report(y_test, y_pred, target_names=class_names, output_dict=True, zero_division=0)
    report_df = pd.DataFrame(report).T
    report_df.to_csv(metrics_dir / "classification_report.csv", encoding="utf-8")

    cm = confusion_matrix(y_test, y_pred, labels=list(range(len(class_names))))
    cm_df = pd.DataFrame(cm, index=class_names, columns=class_names)
    cm_df.to_csv(metrics_dir / "matriz_confusion.csv", encoding="utf-8")

    confused_pairs = []
    for real, predicted in zip(*np.where(cm)):
        if real != predicted and cm[real, predicted] > 0:
            confused_pairs.append(
                {
                    "clase_real": class_names[real],
                    "clase_predicha": class_names[predicted],
                    "cantidad": int(cm[real, predicted]),
                }
            )
    confused_df = pd.DataFrame(confused_pairs, columns=["clase_real", "clase_predicha", "cantidad"])
    if not confused_df.empty:
        confused_df = confused_df.sort_values("cantidad", ascending=False)
    confused_df.to_csv(metrics_dir / "pares_mas_confundidos.csv", index=False, encoding="utf-8")

    metrics = {
        "train_loss": float(train_loss),
        "train_accuracy": float(train_accuracy),
        "train_top5_accuracy": float(train_top5),
        "validation_loss": float(validation_loss),
        "validation_accuracy": float(validation_accuracy),
        "validation_top5_accuracy": float(validation_top5),
        "test_loss": float(test_loss),
        "test_accuracy": float(test_accuracy),
        "test_top5_accuracy": float(test_top5),
        "test_accuracy_sklearn": float(accuracy_score(y_test, y_pred)),
        "test_precision_macro": float(precision_score(y_test, y_pred, average="macro", zero_division=0)),
        "test_recall_macro": float(recall_score(y_test, y_pred, average="macro", zero_division=0)),
        "test_f1_macro": float(f1_score(y_test, y_pred, average="macro", zero_division=0)),
        "test_precision_weighted": float(precision_score(y_test, y_pred, average="weighted", zero_division=0)),
        "test_recall_weighted": float(recall_score(y_test, y_pred, average="weighted", zero_division=0)),
        "test_f1_weighted": float(f1_score(y_test, y_pred, average="weighted", zero_division=0)),
        "num_classes": len(class_names),
        "num_train_embeddings": int(len(y_train)),
        "num_validation_images": int(len(y_validation)),
        "num_test_images": int(len(y_test)),
    }
    metrics["train_validation_accuracy_gap"] = metrics["train_accuracy"] - metrics["validation_accuracy"]
    metrics["validation_test_accuracy_gap"] = metrics["validation_accuracy"] - metrics["test_accuracy"]
    if metrics["train_validation_accuracy_gap"] > 0.12:
        metrics["diagnostico_overfitting"] = "alerta: la accuracy de train supera claramente a validation; revisar regularización/aumentación"
    elif metrics["train_validation_accuracy_gap"] > 0.06:
        metrics["diagnostico_overfitting"] = "gap moderado: hay algo de sobreajuste, pero debe interpretarse junto a test"
    else:
        metrics["diagnostico_overfitting"] = "gap train-validation controlado"
    if metrics["validation_test_accuracy_gap"] > 0.05:
        metrics["diagnostico_generalizacion"] = "validation rinde mejor que test; revisar selección de hiperparámetros o diferencias de distribución"
    else:
        metrics["diagnostico_generalizacion"] = "validation y test son consistentes"

    plot_history(history, args.output_dir)
    plot_split_comparison(metrics, args.output_dir)
    plot_confusion_subset(cm, class_names, args.output_dir)
    plot_prediction_examples(test_paths, y_test, y_pred, probabilities, class_names, args.output_dir, True, args.seed)
    plot_prediction_examples(test_paths, y_test, y_pred, probabilities, class_names, args.output_dir, False, args.seed + 1)

    with (metrics_dir / "resumen_metricas.json").open("w", encoding="utf-8") as output:
        json.dump(metrics, output, ensure_ascii=False, indent=2)
    return metrics, y_pred, probabilities


def save_models(backbone, preprocess_input, head, image_size, class_names, output_dir):
    model_dir = output_dir / "modelo"
    model_dir.mkdir(parents=True, exist_ok=True)
    head.save(model_dir / "clasificador_embeddings.keras")
    inputs = keras.Input(shape=(image_size, image_size, 3))
    x = preprocess_input(inputs)
    x = backbone(x, training=False)
    outputs = head(x, training=False)
    inference_model = keras.Model(inputs, outputs)
    inference_model.save(model_dir / "modelo_aves_colombia.keras")
    with (model_dir / "clases.json").open("w", encoding="utf-8") as output:
        json.dump(class_names, output, ensure_ascii=False, indent=2)


def main():
    args = parse_args()
    keras.utils.set_random_seed(args.seed)
    started = time.time()

    class_names, train_counts = select_classes(args.data_dir, args.max_classes, args.seed)
    if not class_names:
        raise RuntimeError(f"No se encontraron clases en {args.data_dir}")
    print(f"Clases usadas: {len(class_names)}", flush=True)

    samples_by_split = {
        split: gather_samples(args.data_dir, split, class_names, args.max_per_class, args.seed)
        for split in ["train", "validation", "test"]
    }
    print(
        "Imágenes usadas: "
        + ", ".join(f"{split}={len(samples)}" for split, samples in samples_by_split.items()),
        flush=True,
    )

    backbone, preprocess_input = create_backbone(args.image_size)
    embeddings = load_or_extract_embeddings(samples_by_split, class_names, backbone, preprocess_input, args)
    x_train, y_train, _ = embeddings["train"]
    x_validation, y_validation, _ = embeddings["validation"]

    head = build_classifier(x_train.shape[1], len(class_names))
    callbacks = [
        keras.callbacks.EarlyStopping(monitor="val_loss", patience=15, restore_best_weights=True),
        keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=5, min_lr=1e-6),
    ]
    history = head.fit(
        x_train,
        y_train,
        validation_data=(x_validation, y_validation),
        epochs=args.epochs,
        batch_size=args.head_batch_size,
        callbacks=callbacks,
        verbose=1,
    )

    metrics, y_pred, probabilities = evaluate_and_save(head, embeddings, class_names, history, args)
    save_models(backbone, preprocess_input, head, args.image_size, class_names, args.output_dir)

    metrics["elapsed_seconds"] = round(time.time() - started, 2)
    with (args.output_dir / "metricas" / "resumen_metricas.json").open("w", encoding="utf-8") as output:
        json.dump(metrics, output, ensure_ascii=False, indent=2)
    print(json.dumps(metrics, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
