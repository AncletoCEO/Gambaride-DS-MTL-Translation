# Delta for ui-graphics-translation

## ADDED Requirements

### Requirement: Traducción de rótulos de menú y pantallas de UI

El sistema SHALL redibujar el texto inglés en los atlas `tex\0`, `.char` y `.scr` traducidos,
conservando paleta, dimensiones y tamaño del bloque, y reinsertarlos en su ADD/LZS con verificación
de roundtrip.

#### Scenario: Atlas y records traducidos

- **WHEN** se aplica `ganbaride-menu-build` a la ROM soportada
- **THEN** se generan los patches de textura y sprites sin missing ni overflows y la composición de
  los records muestra el texto en inglés

#### Scenario: Pantalla sin texto editable

- **WHEN** un asset contiene solo fondo, arte, dígitos o una fuente de caracteres
- **THEN** el asset queda byte-idéntico al original y se documenta como no editable

### Requirement: Evidencia visual de pantallas traducidas

La entrega SHALL documentar las pantallas y texturas traducidas junto con el reporte de bytes, y
SHALL conservar como pendientes explícitas las verificaciones que requieran emulador.

#### Scenario: Cierre sin emulador

- **WHEN** no hay emulador disponible para la pasada visual
- **THEN** el reporte documenta las pantallas verificadas por composición de records y deja la
  captura de emulador como pendiente
