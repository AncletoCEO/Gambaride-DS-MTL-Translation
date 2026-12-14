# Delta for ui-graphics-translation

## ADDED Requirements

### Requirement: Decodificación de texturas `tex\0`

El sistema SHALL decodificar los assets con magic `tex\0` (header de 40 bytes, paleta RGB555 y
pixel data tiled) y los tilemaps `.scr`/`.char`, produciendo una imagen legible por pantalla.

#### Scenario: Decode de un atlas de menú

- **WHEN** se decodifica `menu_card.tex` con los campos de header validados
- **THEN** la imagen resultante muestra el contenido del asset sin ruido evidente y puede
  re-encodearse

#### Scenario: Roundtrip de textura sin edición

- **WHEN** se decodifica y re-encodea un atlas sin cambios
- **THEN** los bytes del bloque de textura son idénticos a los originales

### Requirement: Catálogo de etiquetas de UI

El sistema SHALL mantener un catálogo que asocie cada pantalla de menú con sus assets, sus
etiquetas visibles y la región de píxeles ocupada por cada etiqueta.

#### Scenario: Pantalla catalogada

- **WHEN** se agrega una pantalla al catálogo
- **THEN** el catálogo registra asset, coordenadas de la etiqueta, tamaño disponible y texto destino

#### Scenario: Etiqueta sin espacio suficiente

- **WHEN** la traducción no entra en la región disponible
- **THEN** la etiqueta se marca como pendiente y se documenta la limitación; no se rompe el atlas

### Requirement: Reemplazo de texto en atlas

El sistema SHALL redibujar el texto inglés en la región catalogada, preservando paleta, dimensiones
y tamaño del bloque, y reinsertar el asset en su ADD/LZS.

#### Scenario: Reinsertar un menú traducido

- **WHEN** se reinserta un atlas traducido
- **THEN** el `.paz` resultante descomprime, el ADD se reconstruye y la pantalla muestra el texto en
  inglés en el emulador

#### Scenario: Asset no modificado

- **WHEN** una pantalla no se tradujo
- **THEN** su asset queda byte-idéntico al original
