# standalone-release

## Purpose

Define los requisitos del CLI standalone `translate.py`: auto-detección y verificación SHA-1 de la ROM soportada, ejecución offline sin dependencias externas, generación de la ROM parcheada, distribución de release licenciada y higiene de copyright.

## Requirements

### Requirement: CLI standalone con auto-detección de ROM

El sistema SHALL exponer `translate.py` como script standalone que acepte una ruta de ROM o,
cuando se omite, busque recursivamente en la carpeta del script y en el directorio actual un
archivo `.nds` cuyo SHA-1 coincida con la ROM soportada y genere la ROM en inglés. SHALL escribir
`<rom>.en.nds` junto a la entrada salvo que se indique `--out`, y SHALL soportar `--strict` y
`--version`.

#### Scenario: Auto-detección sin argumentos

- **WHEN** el usuario ejecuta `python translate.py` sin ruta en una carpeta que contiene la ROM
  soportada
- **THEN** el script selecciona esa ROM, informa la ruta detectada y genera la salida junto a ella

#### Scenario: Ruta explícita y salida por defecto

- **WHEN** el usuario ejecuta `python translate.py "juego.nds"`
- **THEN** se genera `juego.en.nds` en la misma carpeta y se imprime un resumen de cobertura

#### Scenario: Salida explícita

- **WHEN** el usuario pasa `--out ruta/rom.nds`
- **THEN** la ROM se escribe exactamente en esa ruta

#### Scenario: Varias roms candidatas o ninguna soportada

- **WHEN** existen varios `.nds` que coinciden con el SHA-1 soportado o ninguno coincide
- **THEN** el script informa el problema y termina con error sin escribir salida

### Requirement: Verificación de ROM soportada

El sistema SHALL verificar el SHA-1 de la ROM de entrada contra
`029acbe552a0354d7f7ee5778524f444813d6766` (game code `B8RJ`) y rechazar versiones no soportadas
sin escribir archivos.

#### Scenario: ROM soportada

- **WHEN** el SHA-1 coincide con el soportado
- **THEN** la traducción continúa y se informa la versión detectada

#### Scenario: ROM no soportada

- **WHEN** el SHA-1 no coincide
- **THEN** el script termina con error explícito y código de salida distinto de cero, sin generar
  salida

### Requirement: Ejecución offline sin dependencias externas

El script SHALL ejecutarse con la biblioteca estándar de Python, sin red y sin paquetes de
terceros; `ndspy`, Pillow y cualquier dependencia de desarrollo SHALL quedar fuera del flujo de
release.

#### Scenario: Entorno limpio

- **WHEN** el script se ejecuta en un Python soportado sin `ndspy`, Pillow ni otros paquetes
- **THEN** el flujo completo (texto, texturas e historia) termina correctamente

#### Scenario: Fallo de modo estricto

- **WHEN** se ejecuta con `--strict` y hay strings faltantes, overflows, non-ASCII, errores de
  archivo o errores de historia
- **THEN** el script devuelve código de salida distinto de cero e informa el resumen de errores

### Requirement: Distribución de release, licencia y copyright

El release SHALL distribuirse como un zip que contiene `translate.py`, el bundle
`data/ganbaride/`, un `README.txt` con el estado y la licencia, y `LICENSE` con la licencia MIT.
El script SHALL informar su versión (por ejemplo `0.1.0-untested`) en el banner de ejecución y
SHALL permitir marcar el release como prerelease no testeado mientras falte la pasada manual
completa.

#### Scenario: Contenido del zip de release

- **WHEN** se prepara un release
- **THEN** el zip contiene el script, los datos de traducción, el README y la licencia MIT, y no
  contiene ROMs ni assets extraídos

#### Scenario: Versión visible

- **WHEN** se ejecuta `translate.py --version` o cualquier build
- **THEN** se informa la versión del patcher y, si corresponde, el estado de prerelease

### Requirement: Repositorio sin ROMs ni assets con copyright

El repositorio SHALL contener solo código, tests, documentación, licencia y datos de traducción;
las ROMs y los assets extraídos quedan fuera del control de versiones.

#### Scenario: Verificación antes del release

- **WHEN** se prepara el release
- **THEN** `git status` no muestra ROMs ni assets extraídos y `.gitignore` los excluye
