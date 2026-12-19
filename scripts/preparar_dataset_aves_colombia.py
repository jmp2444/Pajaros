import argparse
import csv
import io
import json
import random
import re
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zipfile import ZipFile

GBIF_DOWNLOAD_URL = "https://api.gbif.org/v1/occurrence/download/request/0058208-260226173443078.zip"
GBIF_DOI = "10.15468/dl.ucvbue"
GBIF_CITATION = "iNaturalist contributors, iNaturalist (2026). iNaturalist Research-grade Observations. iNaturalist.org. Occurrence dataset https://doi.org/10.15468/ab3s5x accessed via GBIF.org on 2026-03-24."
DEFAULT_ZIP = Path("data/cache/gbif_colombia_aves_dwca.zip")
DEFAULT_OUTPUT = Path("data/birds/images")
S3_BASE = "https://inaturalist-open-data.s3.amazonaws.com/photos"


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--species", type=int, default=500)
    parser.add_argument("--max-per-species", type=int, default=80)
    parser.add_argument("--min-observations", type=int, default=50)
    parser.add_argument("--image-size", choices=["small", "medium", "large", "original"], default="small")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def normalized_name(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Za-z0-9]+", "_", text.lower()).strip("_")
    return text or "sin_especie"


def iter_table(zip_file, name):
    with zip_file.open(name) as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8", errors="replace")
        header = next(text).rstrip("\n").split("\t")
        for line in text:
            row = line.rstrip("\n").split("\t")
            if len(row) < len(header):
                row.extend([""] * (len(header) - len(row)))
            yield header, row


def indexes(header, names):
    return {name: header.index(name) for name in names}


def scan_image_occurrences(zip_file):
    occurrence_ids = set()
    first = True
    idx = None
    for header, row in iter_table(zip_file, "multimedia.txt"):
        if first:
            idx = indexes(header, ["gbifID", "type", "format", "identifier"])
            first = False
        if row[idx["type"]] == "StillImage" and row[idx["format"]] in {"image/jpeg", "image/png"} and row[idx["identifier"]]:
            occurrence_ids.add(row[idx["gbifID"]])
    return occurrence_ids


def occurrence_indices(header):
    return indexes(
        header,
        [
            "gbifID",
            "species",
            "speciesKey",
            "scientificName",
            "taxonRank",
            "taxonomicStatus",
            "references",
            "eventDate",
            "stateProvince",
        ],
    )


def count_species(zip_file, image_occurrences):
    counts = Counter()
    species_info = {}
    first = True
    idx = None
    for header, row in iter_table(zip_file, "occurrence.txt"):
        if first:
            idx = occurrence_indices(header)
            first = False
        if row[idx["gbifID"]] not in image_occurrences:
            continue
        if row[idx["taxonRank"]] != "SPECIES" or row[idx["taxonomicStatus"]] != "ACCEPTED":
            continue
        species_key = row[idx["speciesKey"]]
        species = row[idx["species"]]
        if not species_key or not species:
            continue
        counts[species_key] += 1
        species_info[species_key] = {
            "species": species,
            "scientific_name": row[idx["scientificName"]],
        }
    return counts, species_info


def sample_occurrences(zip_file, image_occurrences, selected_keys, max_per_species, seed):
    rng = random.Random(seed)
    seen = Counter()
    reservoirs = {key: [] for key in selected_keys}
    selected = set(selected_keys)
    first = True
    idx = None
    for header, row in iter_table(zip_file, "occurrence.txt"):
        if first:
            idx = occurrence_indices(header)
            first = False
        species_key = row[idx["speciesKey"]]
        if species_key not in selected or row[idx["gbifID"]] not in image_occurrences:
            continue
        if row[idx["taxonRank"]] != "SPECIES" or row[idx["taxonomicStatus"]] != "ACCEPTED":
            continue
        seen[species_key] += 1
        record = {
            "gbif_id": row[idx["gbifID"]],
            "species_key": species_key,
            "species": row[idx["species"]],
            "scientific_name": row[idx["scientificName"]],
            "occurrence_url": row[idx["references"]],
            "event_date": row[idx["eventDate"]],
            "state_province": row[idx["stateProvince"]],
        }
        reservoir = reservoirs[species_key]
        if len(reservoir) < max_per_species:
            reservoir.append(record)
        else:
            position = rng.randrange(seen[species_key])
            if position < max_per_species:
                reservoir[position] = record
    return reservoirs


def scan_selected_media(zip_file, selected_occurrence_ids):
    selected = set(selected_occurrence_ids)
    media = defaultdict(list)
    first = True
    idx = None
    wanted = ["gbifID", "type", "format", "identifier", "references", "creator", "license", "rightsHolder"]
    for header, row in iter_table(zip_file, "multimedia.txt"):
        if first:
            idx = indexes(header, wanted)
            first = False
        occurrence_id = row[idx["gbifID"]]
        if occurrence_id not in selected:
            continue
        if row[idx["type"]] != "StillImage" or row[idx["format"]] not in {"image/jpeg", "image/png"}:
            continue
        identifier = row[idx["identifier"]]
        if not identifier:
            continue
        media[occurrence_id].append(
            {
                "identifier": identifier,
                "photo_page": row[idx["references"]],
                "creator": row[idx["creator"]],
                "license": row[idx["license"]],
                "rights_holder": row[idx["rightsHolder"]],
                "format": row[idx["format"]],
            }
        )
    return media


def split_assignments(records, seed, species_key):
    rng = random.Random(seed + int(species_key))
    records = list(records)
    rng.shuffle(records)
    total = len(records)
    if total >= 10:
        test_count = max(1, round(total * 0.15))
        validation_count = max(1, round(total * 0.15))
        if test_count + validation_count >= total:
            test_count = 1
            validation_count = 1
    else:
        test_count = 1 if total >= 3 else 0
        validation_count = 1 if total >= 2 else 0
    train_count = total - validation_count - test_count
    assignments = []
    position = 0
    for split, count in [("train", train_count), ("validation", validation_count), ("test", test_count)]:
        for record in records[position : position + count]:
            assignments.append((split, record))
        position += count
    return assignments


def sized_url(identifier, image_size):
    match = re.search(r"/photos/(\d+)/original\.([A-Za-z0-9]+)$", identifier)
    if not match:
        return None, None, None
    photo_id, extension = match.groups()
    extension = extension.lower()
    return f"{S3_BASE}/{photo_id}/{image_size}.{extension}", photo_id, extension


def fetch_file(url, destination, attempts=3):
    temporary = destination.with_name(destination.name + ".part")
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "AvesIA-dataset-preparation/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response, temporary.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 128)
                    if not chunk:
                        break
                    output.write(chunk)
            temporary.replace(destination)
            return True, ""
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            if attempt == attempts - 1:
                return False, str(exc)
            time.sleep(1.5 * (attempt + 1))
    return False, "error desconocido"


def successful_row(task, destination, media, status):
    url, photo_id, _ = sized_url(media["identifier"], task["image_size"])
    row = {key: value for key, value in task.items() if key != "media_options"}
    row.update(
        {
            "estado": status,
            "photo_id": photo_id,
            "photo_url": url,
            "photo_page": media["photo_page"],
            "creator": media["creator"],
            "license": media["license"],
            "rights_holder": media["rights_holder"],
            "file_path": str(destination),
        }
    )
    return row


def download_task(task):
    destination = Path(task["file_path"])
    if destination.exists() and destination.stat().st_size > 0:
        return successful_row(task, destination, task["media_options"][0], "existente")
    destination.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    for media in task["media_options"]:
        url, photo_id, extension = sized_url(media["identifier"], task["image_size"])
        if not url:
            errors.append("URL de foto no reconocida")
            continue
        if not destination.name.endswith(f".{extension}"):
            destination = destination.with_suffix(f".{extension}")
        ok, error = fetch_file(url, destination)
        if ok:
            return successful_row(task, destination, media, "descargada")
        errors.append(error)
    row = {key: value for key, value in task.items() if key != "media_options"}
    row.update({"estado": "fallo", "error": "; ".join(errors)})
    return row


def main():
    args = parse_args()
    if not args.zip.exists():
        raise FileNotFoundError(f"No existe {args.zip}. Descárgalo desde {GBIF_DOWNLOAD_URL}")

    started = time.time()
    print("Leyendo multimedia del archivo GBIF...", flush=True)
    with ZipFile(args.zip) as zip_file:
        image_occurrences = scan_image_occurrences(zip_file)
        print(f"Observaciones con imagen: {len(image_occurrences)}", flush=True)

        print("Contando especies observadas en Colombia...", flush=True)
        counts, species_info = count_species(zip_file, image_occurrences)
        candidates = [(key, count) for key, count in counts.most_common() if count >= args.min_observations]
        selected_keys = [key for key, _ in candidates[: args.species]]
        print(f"Especies seleccionadas: {len(selected_keys)}", flush=True)

        print("Muestreando observaciones por especie...", flush=True)
        sampled = sample_occurrences(zip_file, image_occurrences, selected_keys, args.max_per_species, args.seed)
        selected_occurrence_ids = [record["gbif_id"] for records in sampled.values() for record in records]
        print(f"Observaciones seleccionadas: {len(selected_occurrence_ids)}", flush=True)

        print("Leyendo metadatos de fotos seleccionadas...", flush=True)
        media_map = scan_selected_media(zip_file, selected_occurrence_ids)

    folder_names = {}
    used_names = set()
    for species_key in selected_keys:
        base = normalized_name(species_info[species_key]["species"])
        folder = base
        if folder in used_names:
            folder = f"{base}_{species_key}"
        used_names.add(folder)
        folder_names[species_key] = folder

    tasks = []
    without_media = 0
    for species_key in selected_keys:
        for split, record in split_assignments(sampled[species_key], args.seed, species_key):
            media_options = media_map.get(record["gbif_id"], [])
            if not media_options:
                without_media += 1
                continue
            first_url, first_photo_id, first_extension = sized_url(media_options[0]["identifier"], args.image_size)
            extension = first_extension or "jpg"
            filename = f"{record['gbif_id']}_{first_photo_id or 'foto'}.{extension}"
            file_path = args.output / split / folder_names[species_key] / filename
            tasks.append(
                {
                    **record,
                    "media_options": media_options,
                    "split": split,
                    "folder": folder_names[species_key],
                    "file_path": str(file_path),
                    "image_size": args.image_size,
                }
            )

    print(f"Fotos a descargar: {len(tasks)}; observaciones sin multimedia usable: {without_media}", flush=True)
    args.output.mkdir(parents=True, exist_ok=True)

    results = []
    completed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [executor.submit(download_task, task) for task in tasks]
        for future in as_completed(futures):
            results.append(future.result())
            completed += 1
            if completed % 250 == 0 or completed == len(tasks):
                print(f"Progreso: {completed}/{len(tasks)}", flush=True)

    successful = [row for row in results if row.get("estado") in {"descargada", "existente"}]
    failed = [row for row in results if row.get("estado") == "fallo"]

    metadata_path = args.output / "atribuciones.csv"
    fields = [
        "split",
        "species",
        "scientific_name",
        "species_key",
        "folder",
        "file_path",
        "gbif_id",
        "occurrence_url",
        "photo_id",
        "photo_url",
        "photo_page",
        "creator",
        "rights_holder",
        "license",
        "event_date",
        "state_province",
        "estado",
    ]
    with metadata_path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(sorted(successful, key=lambda row: (row["split"], row["folder"], row["file_path"])))

    failures_path = args.output / "fallos_descarga.csv"
    if failed:
        with failures_path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(failed[0].keys()), extrasaction="ignore")
            writer.writeheader()
            writer.writerows(failed)

    split_counts = Counter(row["split"] for row in successful)
    species_with_files = {row["species_key"] for row in successful}
    summary = {
        "fuente": "GBIF / iNaturalist research-grade observations",
        "gbif_doi": GBIF_DOI,
        "gbif_citation": GBIF_CITATION,
        "gbif_download_url": GBIF_DOWNLOAD_URL,
        "image_size": args.image_size,
        "species_requested": args.species,
        "species_selected": len(selected_keys),
        "species_with_downloaded_files": len(species_with_files),
        "max_per_species": args.max_per_species,
        "min_observations": args.min_observations,
        "images_downloaded_or_existing": len(successful),
        "download_failures": len(failed),
        "split_counts": dict(split_counts),
        "seed": args.seed,
        "elapsed_seconds": round(time.time() - started, 2),
    }
    with (args.output / "resumen_dataset.json").open("w", encoding="utf-8") as output:
        json.dump(summary, output, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
