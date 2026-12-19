"""Tema y CSS: una guía de campo, no un panel de control.
Papel cálido, tinta oscura, verde de sabana; terracota solo para alertas y avisos.
Lo único oscuro de la pantalla es el espectrograma. Tipografías del sistema: nada se descarga."""
import gradio as gr

from portada import SILUETAS

PAPEL = "#F6F1E7"
PAPEL_2 = "#FBF8F1"
TINTA = "#1D1B16"
TINTA_SUAVE = "#5B5547"
VERDE = "#1F4D3A"
TERRACOTA = "#B5523B"
NOCHE = "#14110F"
LINEA = "#D9CFBC"

SERIF = ["Iowan Old Style", "Palatino", "Georgia", "serif"]
SANS = ["-apple-system", "BlinkMacSystemFont", "Segoe UI", "Helvetica Neue", "Arial", "sans-serif"]
MONO = ["SF Mono", "Menlo", "Consolas", "monospace"]


SABANA = gr.themes.Color(c50="#EEF5F0", c100="#DCE8DF", c200="#B9D1C1", c300="#8DB59C", c400="#5E927A",
                         c500="#3A7058", c600=VERDE, c700="#173B2C", c800="#122F23", c900="#0D2219", c950="#08150F")


def tema() -> gr.themes.Base:
    t = gr.themes.Base(primary_hue=SABANA, font=SANS, font_mono=MONO, radius_size=gr.themes.sizes.radius_md)
    claro = {
        "body_background_fill": PAPEL, "body_text_color": TINTA, "body_text_color_subdued": TINTA_SUAVE,
        "background_fill_primary": PAPEL_2, "background_fill_secondary": PAPEL,
        "block_background_fill": PAPEL_2, "block_border_color": LINEA, "block_label_text_color": TINTA_SUAVE,
        "block_title_text_color": TINTA_SUAVE, "border_color_primary": LINEA,
        "input_background_fill": "#FFFFFF", "input_border_color": LINEA,
        "button_primary_background_fill": VERDE, "button_primary_background_fill_hover": "#173B2C",
        "button_primary_text_color": "#FFFFFF", "button_secondary_background_fill": PAPEL_2,
        "button_secondary_text_color": TINTA, "button_secondary_border_color": LINEA,
        "color_accent_soft": "#E4DCCB", "link_text_color": VERDE, "link_text_color_hover": "#173B2C",
        "link_text_color_visited": VERDE, "checkbox_label_background_fill": PAPEL_2,
        "checkbox_label_background_fill_selected": "#DCE8DF", "checkbox_label_text_color_selected": VERDE,
        "checkbox_border_color_selected": VERDE, "checkbox_background_color_selected": VERDE,
    }
    # Siempre claro: el proyector y la guía de campo son de papel, aunque el sistema esté en modo oscuro
    return t.set(**claro, **{k + "_dark": v for k, v in claro.items()})


CSS = f"""
.gradio-container {{ max-width: none !important; }}
.app {{ padding-left: min(32px, 3vw) !important; padding-right: min(32px, 3vw) !important; }}
@media (min-width: 701px) {{
  .gradio-container {{ padding-left: max(16px, calc((100vw - 1240px) / 2)) !important;
    padding-right: max(16px, calc((100vw - 1240px) / 2)) !important; }}
}}
.gradio-container {{ background-color: {PAPEL}; background-image: url("{SILUETAS}"),
  radial-gradient(1400px 520px at 80% -10%, #E3EBDD 0%, transparent 70%);
  background-size: 440px 440px, auto; background-attachment: fixed; }}

.portada {{ position: relative; height: 230px; border-radius: 18px; overflow: hidden; margin: 4px 0 6px;
  background: #24402F; box-shadow: 0 10px 30px -18px rgba(20, 17, 15, .6); }}
.portada.sola {{ height: auto; padding: 26px 28px; background: {VERDE}; }}
.portada .tira {{ display: flex; height: 100%; }}
.portada .tira img {{ flex: 1 1 0; min-width: 0; height: 100%; object-fit: cover; display: block; }}
.portada .velo {{ position: absolute; inset: 0;
  background: linear-gradient(90deg, rgba(20,17,15,.82) 0%, rgba(31,77,58,.62) 48%, rgba(31,77,58,.05) 100%); }}
.portada .texto {{ position: absolute; left: 30px; bottom: 26px; right: 30px; }}
.portada.sola .texto {{ position: static; }}
.portada h1 {{ font-family: {", ".join(SERIF)}; font-size: 3rem; line-height: 1.05; margin: 0; color: {PAPEL} !important; }}
.portada p {{ margin: 6px 0 0; color: #E6DFCE !important; font-size: 1.1rem; }}
.portada .credito-portada {{ position: absolute; right: 14px; bottom: 8px; color: rgba(246, 241, 231, .8);
  font-size: 0.72rem; }}
.portada.hero {{ height: auto; overflow: visible; background: none; box-shadow: none; margin: 4px 0 76px; }}
.portada.hero .imagen {{ height: 400px; border-radius: 20px; overflow: hidden;
  box-shadow: 0 18px 40px -22px rgba(20, 17, 15, .7); }}
.portada.hero .imagen img {{ width: 100%; height: 100%; object-fit: cover; object-position: 50% 24%; display: block; }}
.portada.hero .texto {{ position: absolute; left: 32px; bottom: -24px; right: auto; max-width: calc(100% - 64px);
  background: rgba(251, 248, 241, .97); border: 1px solid {LINEA}; border-radius: 16px; padding: 16px 26px 18px;
  box-shadow: 0 12px 28px -18px rgba(20, 17, 15, .6); }}
.portada.hero h1 {{ color: {TINTA} !important; font-size: 2.7rem; }}
.portada.hero p {{ color: {TINTA_SUAVE} !important; font-size: 1.05rem; }}

.banda {{ position: relative; height: 130px; border-radius: 14px; overflow: hidden; margin-bottom: 14px; background: #24402F; }}
.banda img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.banda::after {{ content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(90deg, rgba(20,17,15,.72) 0%, rgba(31,77,58,.35) 45%, rgba(31,77,58,0) 80%); }}
.banda .frase {{ position: absolute; z-index: 1; left: 22px; bottom: 16px; color: {PAPEL};
  font-family: {", ".join(SERIF)}; font-size: 1.7rem; font-weight: 700; text-shadow: 0 1px 12px rgba(0,0,0,.45); }}
.banda .credito {{ position: absolute; z-index: 1; right: 12px; bottom: 6px; color: rgba(246,241,231,.85); font-size: 0.72rem; }}

.encabezado {{ padding: 8px 4px 4px; }}
.encabezado h1 {{ font-family: {", ".join(SERIF)}; font-size: 2.3rem; line-height: 1.1; margin: 0; color: {TINTA}; }}
.encabezado p {{ margin: 4px 0 0; color: {TINTA_SUAVE}; font-size: 1.05rem; }}

.tarjeta {{ background: {PAPEL_2}; border: 1px solid {LINEA}; border-radius: 14px; padding: 24px; color: {TINTA}; }}
.tarjeta.vacia {{ color: {TINTA_SUAVE}; font-size: 1.15rem; padding: 36px 24px 44px; text-align: center; }}
.tarjeta.vacia::before {{ content: ""; display: block; height: 110px; margin-bottom: 8px;
  background: url("{SILUETAS}") no-repeat 30% 40% / 300px; }}
.tarjeta.error {{ border-color: {TERRACOTA}; color: {TERRACOTA}; font-size: 1.1rem; }}
.tarjeta h2 {{ font-family: {", ".join(SERIF)}; font-weight: 700; margin: 0; }}

.principal {{ display: grid; grid-template-columns: minmax(180px, 38%) 1fr; gap: 24px; align-items: center; }}
.principal h2 {{ font-size: 2.2rem; line-height: 1.1; }}
.principal i {{ display: block; color: {TINTA_SUAVE}; font-size: 1.1rem; margin: 2px 0 8px; }}
.porcentaje {{ font-family: {", ".join(SERIF)}; font-size: 64px; line-height: 1; font-weight: 700; color: {VERDE}; margin-bottom: 8px; }}
.foto {{ margin: 0; }}
.foto img {{ width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 10px; display: block; }}
.foto figcaption {{ font-size: 0.8rem; color: {TINTA_SUAVE}; margin-top: 4px; }}
.foto figcaption a {{ color: inherit; }}
.sin-foto {{ aspect-ratio: 4 / 3; border-radius: 10px; background: #E9E1CF; display: grid; place-items: center;
  text-align: center; padding: 12px; font-family: {", ".join(SERIF)}; font-size: 1.3rem; color: {TINTA_SUAVE}; }}

.barra {{ height: 6px; background: #E4DCCB; border-radius: 3px; overflow: hidden; grid-column: 1 / -1; }}
.barra span {{ display: block; height: 100%; background: {VERDE}; border-radius: 3px; }}
.otras {{ margin-top: 20px; display: grid; gap: 14px; }}
.otra {{ display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; font-size: 1.15rem; }}
.otra .pct {{ font-variant-numeric: tabular-nums; color: {TINTA_SUAVE}; }}
.otras.gris .otra {{ opacity: 0.65; }}
.otras.gris .barra span {{ background: {TINTA_SUAVE}; }}

.estado h2 {{ font-size: 2.4rem; }}
.estado p {{ font-size: 1.15rem; margin: 8px 0 0; }}
.estado .parecida {{ color: {TINTA_SUAVE}; margin-top: 18px; }}

.ficha {{ margin-top: 22px; padding-top: 16px; border-top: 1px solid {LINEA}; }}
.ficha .datos {{ margin: 0 0 10px; padding-left: 1.1rem; font-size: 1.05rem; line-height: 1.5; }}
.ficha .categorias {{ margin: 0; color: {TINTA_SUAVE}; }}

.alerta {{ background: #F7E4DD; border-left: 6px solid {TERRACOTA}; border-radius: 8px; padding: 14px 18px; margin-bottom: 18px; }}
.alerta b {{ color: {TERRACOTA}; font-size: 1.15rem; }}
.alerta p {{ margin: 6px 0 0; font-size: 1rem; }}
.alerta small {{ font-size: 0.95rem; }}
.alerta a {{ color: {TINTA}; }}
.aviso-prueba {{ background: {TERRACOTA}; color: #FFFFFF; border-radius: 8px; padding: 10px 16px; margin-bottom: 18px; font-size: 1.1rem; }}
.aviso-prueba small {{ opacity: 0.85; }}

#espectro, #espectro .image-container, #espectro img {{ background: {NOCHE} !important; border-radius: 12px; }}

.nota {{ color: {TINTA_SUAVE}; font-size: 0.9rem; margin-top: 6px; }}
.pie {{ margin-top: 28px; padding-top: 14px; border-top: 1px solid {LINEA}; color: {TINTA_SUAVE}; font-size: 0.9rem; }}
.pie p {{ margin: 0 0 6px; }}
.pie .modelos {{ margin: 0; padding-left: 1.1rem; }}
.pendiente {{ color: {TINTA_SUAVE}; font-size: 1.1rem; padding: 32px 8px; }}

.cuadricula h2, #hackaton h2 {{ font-family: {", ".join(SERIF)}; font-size: 1.7rem; margin: 26px 0 8px; }}
#hackaton p, #hackaton li {{ font-size: 1.1rem; line-height: 1.55; }}
#hackaton em {{ color: {TINTA_SUAVE}; }}
#hackaton img {{ max-width: 100%; border-radius: 10px; }}
.cuadricula .zona h3 {{ font-size: 1rem; color: {TINTA_SUAVE}; margin: 18px 0 8px; font-weight: 600; }}
.aves {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 14px; }}
.ave {{ margin: 0; }}
.ave img {{ width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 10px; display: block; }}
.ave figcaption {{ display: grid; margin-top: 4px; font-size: 0.95rem; }}
.creditos {{ margin-top: 18px; color: {TINTA_SUAVE}; font-size: 0.9rem; }}
.creditos summary {{ cursor: pointer; }}
.creditos ul {{ columns: 2; padding-left: 1.1rem; }}
.ave figcaption i {{ color: {TINTA_SUAVE}; font-size: 0.85rem; }}

.resultados section {{ margin-bottom: 28px; }}
.resultados h2 {{ font-family: {", ".join(SERIF)}; font-size: 1.7rem; margin: 0 0 14px; }}
.resultados h3 {{ font-size: 1rem; color: {TINTA_SUAVE}; margin: 0 0 6px; font-weight: 600; }}
.pruebas {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
.prueba {{ background: {PAPEL_2}; border: 1px solid {LINEA}; border-radius: 14px; padding: 18px 20px; }}
.prueba .valor {{ font-family: {", ".join(SERIF)}; font-size: 56px; line-height: 1.05; font-weight: 700; color: {VERDE}; }}
.prueba .valor.pendiente {{ font-size: 1.5rem; padding: 14px 0; color: {TINTA_SUAVE}; font-weight: 400; }}
.prueba .ic {{ color: {TINTA_SUAVE}; font-size: 1.1rem; min-height: 1.4em; }}
.prueba small {{ display: block; color: {TINTA_SUAVE}; margin-bottom: 8px; }}
.nlc {{ margin: 14px 2px 0; font-size: 1.1rem; }}
.corridas table {{ width: 100%; border-collapse: collapse; font-size: 1.05rem; border: none; }}
.corridas th, .corridas td {{ border-left: none !important; border-right: none !important; }}
.corridas th, .corridas td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid {LINEA}; }}
.corridas th {{ color: {TINTA_SUAVE}; font-weight: 600; }}

@media (max-width: 700px) {{
  .row {{ flex-direction: column !important; flex-wrap: nowrap !important; width: 100% !important; }}
  .column {{ min-width: 0 !important; width: 100% !important; flex: none !important; }}
  .gradio-container {{ padding-left: 0 !important; padding-right: 0 !important; }}
  [role="tab"] {{ padding-left: 9px !important; padding-right: 9px !important; font-size: 13px !important; }}
  html, body {{ overflow-x: hidden; }}
  .foto img, .sin-foto {{ aspect-ratio: 16 / 9; }}
  .portada {{ height: 170px; }}
  .portada.hero {{ height: auto; margin-bottom: 14px; }}
  .portada.hero .imagen {{ height: 230px; }}
  .portada.hero .texto {{ position: relative; left: auto; bottom: auto; max-width: none; margin: -26px 12px 0; padding: 12px 18px 14px; }}
  .portada.hero h1 {{ font-size: 2rem; }}
  .banda {{ height: 96px; }}
  .banda .frase {{ font-size: 1.3rem; left: 16px; bottom: 12px; }}
  .banda .credito {{ display: none; }}
  .portada .tira img:nth-child(n+4) {{ display: none; }}
  .portada h1 {{ font-size: 2.1rem; }}
  .portada p {{ font-size: 0.95rem; }}
  .portada .texto {{ left: 18px; right: 18px; bottom: 18px; }}
  .portada .credito-portada {{ display: none; }}
  .encabezado h1 {{ font-size: 2rem; }}
  .principal {{ grid-template-columns: 1fr; }}
  .porcentaje {{ font-size: 56px; }}
  .tarjeta {{ padding: 16px; }}
  .pruebas {{ grid-template-columns: 1fr; }}
}}
"""
