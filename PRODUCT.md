# Product Context - [Product Name]

> **This file is EXTENSIBLE and will never be replaced by @ancleto/spec**
>
> Fill in the sections according to your product/project. AI agents read this file to understand product-specific context.

## Project Type

- CLI de parcheo de ROMs de Nintendo DS (Kamen Rider Battle: Ganbaride).
- El release entrega un script que recibe la ROM del usuario y genera la ROM en inglés.

---

## Tech Stack

- **Runtime**: Python >=3.12 (runtime solo stdlib)
- **Lenguaje**: Python (herramientas internas en `tools/nds_translate/`)
- **Testing**: pytest (`python -m pytest tests/`)
- **Análisis/desarrollo**: `ndspy` y `pillow` (no requeridos por el script de release)
- **Infra / CI/CD**: GitHub (repo y release del zip con el script + datos de traducción)

---

## AI Memory (.ancleto/memory.db)

- **Repository App ID**: ancleto.[Product Name]
- **Scope**: `project:[Product Name]`

> Usage and recovery contract: see the `LOCKED: memory-protocol` block in `AGENTS.md`. Memory lives in `.ancleto/memory.db` (SQLite + FTS5) and never leaves the repo.

---

## Azure DevOps (Optional)

_Fill in ONLY if this project uses Azure DevOps for Work Items._

- **Organization URL**: https://dev.azure.com/your-org
- **Team Project**: YourProject

**Work item fetch command (single-line CLI execution):**

```bash
ORG=$(grep -Eim1 '\*\*(Organization URL|Organization)\*\*:' PRODUCT.md | grep -oE 'https?://[^ `"]+') && \
az boards work-item show --id <id> --org "$ORG" --expand none --fields System.Id,System.Title,System.WorkItemType,System.TeamProject,System.State,System.Description,Microsoft.VSTS.Common.AcceptanceCriteria \
 | sed 's/\\r\\n/\n/g; s/\\n/\n/g; s/<[^>]*>//g; s/&nbsp;/ /g; s/&quot;/"/g; s/&lt;/</g; s/&gt;/>/g; s/&amp;/\&/g' \
 | fold -s -w 200
```

- **Required inputs**: `id` + `org` (leído del campo `Organization URL` por `grep`). No pasar
  `--project` (falla).
- `--expand none --fields` es obligatorio (el default `--expand all` trae el work item completo).
- `sed` + `fold` no son cosméticos: `System.Description` llega en una sola línea HTML de hasta
  70k chars y el runtime trunca a 2k sin ellos.
- Setup: `az extension add --name azure-devops`; alcanza con `az login`.

---

## Project Structure

```text
translate.py              # CLI de release (entrada del usuario)
tools/nds_translate/      # extracción, inyección, LZS/ADD, CLI de desarrollo
data/ganbaride/           # manifiestos y datos de traducción (sin ROMs)
docs/                     # glosario, notas por juego, workflow, catálogo de UI
tests/                    # pytest con fixtures sintéticos
aspec/
  config.yaml
  changes/
```

---

## Critical Files & Guardrails

**Take special care when modifying:**

- `tools/nds_translate/paz/` (LZS/ADD y offsets del Nitro FS)
- `tools/nds_translate/injector.py` (presupuesto de bytes y marcadores)
- `data/ganbaride/*.jsonl` (memoria de traducción: no degradar traducciones existentes)

**Avoid:**

- Commitear ROMs o assets extraídos (copyright)
- Cambiar longitudes de string o mover offsets de punteros
- Declarar una traducción como completa sin reporte de cobertura y evidencia de emulador

---

## Project Commands

- `python -m pytest tests/` → Run tests
- `python translate.py "<rom>.nds"` → Genera la ROM en inglés (release)
- `python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride` → extracción (dev)
- `python -m tools.nds_translate ganbaride-inject "<rom>.nds" --manifest ... --translations ... --out ... --rebuild` → inyección (dev)

> Format check: not-configured (el proyecto no declara formatter).

<!-- LOCKED: test-block -->
Contexto gestionado por @ancleto/spec — no editar: se re-aplica en cada actualizacion.
<!-- /LOCKED: test-block -->
