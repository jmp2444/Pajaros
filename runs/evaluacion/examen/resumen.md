# Resultados en examen

Solo aves, una respuesta por grabación. Entre paréntesis, el intervalo del 95 %.

| Modelo | Aves | Top-1 | Top-3 | F1 macro | Responde | Acierto si responde |
|---|---|---|---|---|---|---|
| R6-b0-mas-datos | 267 | 78,6 % (73,8 % a 83,5 %) | 89,5 % (85,4 % a 93,3 %) | 0,757 (0,698 a 0,801) | 90,6 % | 82,6 % |
| R1-ajuste-ruido | 267 | 75,7 % (70,4 % a 80,5 %) | 89,9 % (86,1 % a 93,3 %) | 0,733 (0,660 a 0,780) | 89,9 % | 80,8 % |
| R5-b2 | 267 | 76,8 % (71,5 % a 81,7 %) | 86,9 % (82,8 % a 90,6 %) | 0,719 (0,655 a 0,760) | 89,9 % | 82,1 % |
| R3-sin-ruido | 267 | 67,4 % (61,4 % a 72,7 %) | 86,5 % (82,4 % a 90,6 %) | 0,638 (0,570 a 0,681) | 89,9 % | 73,3 % |
| R2-desde-cero | 267 | 65,5 % (59,9 % a 71,2 %) | 82,0 % (77,5 % a 86,1 %) | 0,597 (0,531 a 0,645) | 86,1 % | 74,4 % |
| R4-cnn-camilo | 267 | 25,5 % (20,2 % a 30,7 %) | 43,8 % (37,8 % a 49,8 %) | 0,228 (0,175 a 0,266) | 90,3 % | 27,8 % |

**No la conozco** (aves que nunca se entrenaron):

| Modelo | Grabaciones | Rechaza | AUROC |
|---|---|---|---|
| R6-b0-mas-datos | 90 | 46,7 % | 0,850 |
| R1-ajuste-ruido | 90 | 41,1 % | 0,767 |
| R5-b2 | 90 | 42,2 % | 0,772 |
| R3-sin-ruido | 90 | 51,1 % | 0,797 |
| R2-desde-cero | 90 | 44,4 % | 0,743 |
| R4-cnn-camilo | 90 | 16,7 % | 0,466 |
