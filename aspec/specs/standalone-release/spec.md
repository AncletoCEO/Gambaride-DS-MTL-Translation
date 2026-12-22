# standalone-release

## Purpose

Define los requisitos del CLI standalone `translate.py`, verificación de la ROM soportada por SHA-1, ejecución offline sin dependencias externas e higiene de copyright del repositorio.

## Requirements

### Requirement: CLI de traducción con ROM aportada por el usuario

El sistema SHALL exponer un script `translate.py <rom.nds> [--out <archivo>]` que lea la ROM
original, aplique las traducciones bundleadas y escriba la ROM en inglés.

#### Scenario: Ejecución estándar

- **WHEN** el usuario ejecuta `python translate.py "juego.nds"`
- **THEN** se genera `juego.en.nds` en la misma carpeta y se imprime un resumen de cobertura

#### Scenario: Salida explícita

- **WHEN** el usuario pasa `--out ruta/rom.nds`
- **THEN** la ROM se escribe exactamente en esa ruta

### Requirement: Verificación de ROM soportada

El sistema SHALL verificar el SHA-1 de la ROM de entrada y rechazar versiones no soportadas sin
escribir archivos.

#### Scenario: ROM soportada

- **WHEN** el SHA-1 coincide con el soportado
- **THEN** la traducción continúa e informa la versión detectada

#### Scenario: ROM no soportada

- **WHEN** el SHA-1 no coincide
- **THEN** el script termina con error explícito y código de salida distinto de cero, sin generar
  salida

### Requirement: Ejecución offline sin dependencias externas

El script SHALL ejecutarse con la biblioteca estándar de Python, sin red y sin paquetes de terceros.

#### Scenario: Entorno limpio

- **WHEN** el script se ejecuta en un Python soportado sin `ndspy` ni otros paquetes instalados
- **THEN** el flujo completo termina correctamente

### Requirement: Repositorio sin ROMs ni assets con copyright

El repositorio SHALL contener solo código, tests, documentación y datos de traducción; las ROMs y los
assets extraídos quedan fuera del control de versiones.

#### Scenario: Verificación antes del release

- **WHEN** se prepara el release
- **THEN** `git status` no muestra ROMs ni assets extraídos y `.gitignore` los excluye
