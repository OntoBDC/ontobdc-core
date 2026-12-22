# OntoBDC

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

OntoBDC (`ontobdc` on PyPI) is the local engine of [InfoBIM](https://infobim.org). It turns a directory into a container: the files stay where they are, and a hidden `.__ontobdc__/` folder holds the container identity, a Frictionless Data Package, an RO-Crate and per-dataset metadata. The CLI entry point is `ontobdc` (`ontobdc.cli:main`). This tree is version 0.30.0.

Built by BrasiData (Elias Magalhães, [EliasMPJunior](https://github.com/EliasMPJunior)). The web app is [databim.tech](https://databim.tech). The InfoBIM command line is the separate `infobim` package.

## Requirements

Python `>=3.10` (`requires-python` in `pyproject.toml`).

```bash
pip install ontobdc
```

Runtime dependencies, as pinned in `pyproject.toml`. Unlisted packages have no version pin:

| Package | Pin |
|---|---|
| pydantic, PyYAML, rfc3987, rdflib, requests, frictionless, sismic, pyfiglet, pyshacl, textual, Jinja2, rocrate, openpyxl | none |
| brasidatacenter | `>=0.18.0` |
| pillow | `>=10.0.0` |
| pillow-heif | `>=0.18.0` |

Optional extras:

| Extra | Installs |
|---|---|
| `ontobdc[dev]` | `ontobdc-dev` |
| `ontobdc[view]` | `ontobdc-view` |
| `ontobdc[a3]` | pillow, stanza, `sentence-transformers>=3.0` |

`pytest` is not a dependency of this package.

## Workspace and container

`ontobdc init` in the current directory creates the storage root: `.__ontobdc__/config.yaml`, `.__ontobdc__/storage.ttl` (the index of containers) and `.__ontobdc__/context.ttl`.

A container is a folder whose `.__ontobdc__/container.ttl` exists. `ontobdc container --create <path>` writes that metadata, the Data Package and the RO-Crate, and registers the folder in the storage index. A dataset is a subfolder of a container with its own `.__ontobdc__/dataset.ttl`. Entity rows are a CSV spreadsheet or Turtle files in the dataset; CSV is used when both exist.

Most container commands take `--container <id-or-path>`. Without it, the container is resolved from the current directory. `container --delete <id>` removes the index entry and leaves the files on disk.

## Output

These flags are stripped before command routing, so they can be added to any command:

| Flag | Effect |
|---|---|
| *(none)* | Framed terminal (`rich`). `ONTOBDC_CLI_BORDERLESS=1` prints the same response without the frame. |
| `--json` | The response as JSON (`title`, `description`, `content`, `severity`). |
| `--html` | Same printed JSON as `--json`. It does not write an HTML page. |
| `--silent`, `-s` | Run the command and do not print the response. |
| `--log-level <level>` | RFC 5424 name (`EMERGENCY`, `ALERT`, `CRITICAL`, `ERROR`, `WARNING`/`WARN`, `NOTICE`, `SUCCESS`, `INFO`/`INFORMATIONAL`, `DEBUG`). Default is `NOTICE`. Also `--log-level=<level>`. |

`container --inspect --interactive` (`-i`) opens a Textual tree (search; `e` expand all, `c` collapse all, `q` quit, arrows, Enter or Space to toggle). The command returns an interactive response, and the shell does not print it again.

`ontobdc` with no arguments prints the command tree. `ontobdc --help` / `-h` prints a one-line summary of each top-level command. `ontobdc <command> --help` prints that command. `ontobdc --version` / `-v` prints the installed version.

## Commands

### `init`

| Command | What it does |
|---|---|
| `ontobdc init` | Create the storage root in the current directory. |
| `ontobdc init --addon <folder or GitHub tree URL>` | Add an addon from a local folder or `https://github.com/<owner>/<repo>/tree/<ref>/<folder>`. |

### `container`

| Command | What it does |
|---|---|
| `ontobdc container --create <path>` | Create a container at `<path>` and register it. |
| `ontobdc container --list` (`-l`) | List containers in the storage index. |
| `ontobdc container --inspect [--container <id-or-path>]` | Print one container. |
| `ontobdc container --inspect --interactive` (`-i`) | Same data in a Textual tree. |
| `ontobdc container --refresh [--container <id-or-path>] [--config <yaml-or-json>]` | Rebuild datasets, the Data Package and the RO-Crate from the files on disk. `--config` copies application constraints into the container config. |
| `ontobdc container --health [--container <id-or-path>] [--config <yaml-or-json>]` | Report whether metadata, the index and the manifests agree. It does not repair them. |
| `ontobdc container --usage [--container <id-or-path>]` | File count and size, in total and by type. |
| `ontobdc container --update <source> [--container <id-or-path>]` | Write container metadata. `<source>` is a `.json` file, a one-row `.csv` file, a JSON object, or `key=value` assignments separated by commas. |
| `ontobdc container --attach [--container-path <path>\|--container <path>] [--config <yaml-or-json>]` | Register an existing container on this storage root, then refresh it. Without a path, the current directory is the container. |
| `ontobdc container --scan [--root <folder>]` | Scans a tree of folders (the current directory by default) for containers, registered or not, and answers each one's name, description and path relative to the root. A container that cannot be read is answered apart. |
| `ontobdc container --delete <id>` | Unregister a container. Files stay. |
| `ontobdc container --reconcile [--container <id-or-path>]` | List files the RO-Crate names that are missing on disk, and files of the same name elsewhere, and record the current state in the crate history. |
| `ontobdc container --remote <http(s)-url>` | Download a remote `.obdc` file into the current directory. An existing file of the same name is not overwritten. |
| `ontobdc container --create-dataset <title> [--container <id-or-path>]` | Create a dataset. The title must contain a letter or a digit; the folder name is the slug. |
| `ontobdc container --delete-dataset <name> [--container <id-or-path>] [--purge]` | Unregister a dataset. `--purge` also deletes its folder. |
| `ontobdc container --attach-dataset <folder> [--container <id-or-path>]` | Register a folder of the container that carries a dataset's metadata (for example one copied from another container), make the dataset the container's own, then refresh. The refresh warns about datasets it finds and does not register. |
| `ontobdc container --add-triple '<subject>;<predicate>;<object>' [--container <id-or-path>]` | Append one triple to `container.ttl`. |
| `ontobdc container --triple '<subject>[;<predicate>]' [--container <id-or-path>]` | List what `container.ttl` says about a subject. |
| `ontobdc container --entity [--container <id-or-path>]` | List the entity types kept in the container. |
| `ontobdc container --entity <type> --dataset [--container <id-or-path>]` | Ensure the container has a dataset for that type. |
| `ontobdc container --entity <type> --list [--container <id-or-path>]` | List instances. `<type>` is an IRI or a name the ontology publishes. |
| `ontobdc container --entity <type> --tree [--container <id-or-path>]` | Same instances as a tree, using the facade. |
| `ontobdc container --entity <type> --create <source> [--container <id-or-path>]` | Create one instance. `<source>` is a `.json` file, a `.csv` file, a JSON object, or comma-separated `key=value` assignments. The facade supplies defaults and rejects unknown fields. |
| `ontobdc container --entity <id> --inspect [--container <id-or-path>]` | Print one instance. |
| `ontobdc container --entity <id> --update <source> [--container <id-or-path>]` | Change fields. `<source>` has the same forms as `--create`. |
| `ontobdc container --entity <id> --delete [--container <id-or-path>]` | Remove one instance. |

### `annotate`

The component token is `annotate`. Annotation types are the subclasses of `Annotation` in the brasidatacenter ontology `http://datacenter.app.br/ontology/domain/annotation/taxonomy/type.ttl`. A type is named by its IRI or by a label or identifier in any language (`note`, `issue`, `question`, and whatever else that ontology declares). There is no fixed list in this package.

| Command | What it does |
|---|---|
| `ontobdc annotate --title "<title>" [--type <type>] [--text "<text>"] [--author "<name>"] [--completed-at <ISO-8601>] [--related <file>]... [--container <id>]` | Create an annotation. `--type` defaults to `note`. `--related` may be repeated. |
| `ontobdc annotate --type <type> --point <drawing>` | Create an annotation on points picked on a drawing. This package has no viewer: the caller must inject one, and the command fails naming what is missing. |
| `ontobdc annotate --list [--type <type>] [--open] [--container <id>]` | List annotations grouped by ontology type. `--open` keeps those with no `completed_at`. |
| `ontobdc annotate --guid <id> [--type <type>] [--title "<title>"] [--text "<text>"] [--author "<name>"] [--completed-at <ISO-8601>] [--related <file>]... [--container <id>]` | Change the named fields. `--related` replaces the related documents. |
| `ontobdc annotate --guid <id> --clear <text\|author\|related\|completed_at\|geometry>... [--container <id>]` | Empty optional fields. Title and type cannot be cleared. |
| `ontobdc annotate --export excel --type <type> [--only <id\|id...>] [--output <file>] [--language <en\|pt-br\|es-es>] [--container <id>]` | Write an Excel workbook (index, photo archive, one carousel sheet per photo). `excel` is the only format. Default language is `en`. Without `--output` the workbook stays with the export ETL files. |
| `ontobdc annotate --guid <id> --shape <name> [--param <name>=<value>]... [--stroke <#rrggbb>] [--stroke-width <number>] [--fill <#rrggbb>] [--container <id>]` | Append a shape. Flat: `rectangle`, `circle`, `amoeba`, `cross`. Spatial: `box`, `cylinder`, `sphere`, `lollipop`. |
| `ontobdc annotate --guid <id> --move-geometry <geometry-id> --by <dx,dy[,dz]> [--container <id>]` | Move one geometry. |
| `ontobdc annotate --guid <id> --delete-geometry <geometry-id> [--container <id>]` | Remove one geometry. |
| `ontobdc annotate --guid <id> --restore-geometry <geometry-id> --wkt <text> --position <n> [--shape <name>] [--stroke <#rrggbb>] [--stroke-width <number>] [--fill <#rrggbb\|none>] [--container <id>]` | Put a geometry back at index `<n>`. |
| `ontobdc annotate --guid <id> --style-geometry <geometry-id> [--stroke <#rrggbb>] [--stroke-width <number>] [--fill <#rrggbb\|none>] [--container <id>]` | Change stroke and fill. |
| `ontobdc annotate --guid <id> --view <base64 of a PNG> [--container <id>]` | Store the PNG of the document as the person left it. |

### `comment`

Comments are allowed when the entity facade declares `facade:isCommentable`.

| Command | What it does |
|---|---|
| `ontobdc comment --guid <entity-id> --create <text> [--author <name>] [--reply-to <comment-id>] [--container <id>]` | Append a comment, or a reply. |
| `ontobdc comment --guid <entity-id> --list [--container <id>]` | List the thread. |
| `ontobdc comment --update <comment-id> [--text <text>] [--author <name>] [--container <id>]` | Change text or author. |
| `ontobdc comment --delete <comment-id> [--container <id>]` | Remove a comment and its replies. |

### `context`

| Command | What it does |
|---|---|
| `ontobdc context --entity --inspect` | List every entity brasidatacenter publishes. |
| `ontobdc context --entity <iri> --inspect` | Print the facade of one entity. |
| `ontobdc context --term <text> --inspect` | Inspect a value in the context dictionary. |
| `ontobdc context --suggestion [--container <id-or-path>]` | Suggest an ontology class for each file the RO-Crate lists, from the file paths. |

### `storage`, `job`, `run`

| Command | What it does |
|---|---|
| `ontobdc storage --inspect` | Print the storage root of this execution. |
| `ontobdc job --create <graph URL or path> --procedure <node> [--container <id-or-path>] [--<parameter> <value>]...` | Create a job for one node of a graph and start it outside this process. The graph is an `http(s)` URL or a local path. |
| `ontobdc job --list` (`-l`) `[--finished \| --all] [--container <id-or-path>]` | Active jobs, finished jobs, or both. Without `--container`, every registered container. |
| `ontobdc job --clear [--container <id-or-path>]` | Delete jobs that finished with no error. |
| `ontobdc job --purge [--container <id-or-path>]` | Delete every job that is not running. |
| `ontobdc run --capability <capability-id> [--container <id-or-path>]` | Run one capability by its `METADATA.id`. |
| `ontobdc run --fsm <statechart.yaml> [--container <id>] [--<parameter-name> <value>]...` | Run the state machine whose YAML is that file or a path inside an installed package. Extra flags are the machine's parameters. |

### Delegated commands

These commands do nothing unless the other package is installed or a checkout sits next to this one. They replace this process with that package's CLI.

| Command | Forwards to |
|---|---|
| `ontobdc view ...` | `python -m ontobdc_view` ([ontobdc-view](https://github.com/EliasMPJunior/ontobdc-view)). HTML presentation lives there, not in this package. |
| `ontobdc ddock ...` | The same package, with the `ddock` token kept (`ontobdc ddock --install` becomes `ontobdc-view ddock --install`). |
| `ontobdc a3 ...` | `python -m ontobdc_a3` ([ontobdc-a3](https://github.com/EliasMPJunior/ontobdc-a3)). |
| `ontobdc dev ...` | `python -m ontobdc_dev` ([ontobdc-dev](https://github.com/EliasMPJunior/ontobdc-dev)). `ontobdc dev doc --create ...` adds `--system ontobdc` when `--system` is omitted. |

## Example

```bash
pip install ontobdc
mkdir -p ~/my-workspace && cd ~/my-workspace
ontobdc init
ontobdc container --create my-container
cd my-container
ontobdc container --inspect
ontobdc container --refresh
ontobdc container --health
ontobdc container --usage
ontobdc annotate --type note --title "Review the plans" --text "Check sheet A1"
ontobdc annotate --list --open
ontobdc container --entity
```

`--entity <type>` needs an IRI or a name the installed brasidatacenter ontology publishes. The fields in `--create` have to be fields of that type's facade.

## Layout

```
src/ontobdc/
  cli/         entry point, command routing, terminal frame
  container/   containers, datasets, entities, health, refresh
  storage/     storage root and on-disk names
  annotate/    annotation commands and the annotation model
  comment/     comment threads
  context/     facades, dictionary, file-meaning suggestions
  job/         jobs
  run/         capability and state-machine runners
  view/        proxy to ontobdc-view
  ddock/       proxy to ontobdc-view (ddock token)
  a3/          proxy to ontobdc-a3
  dev/         proxy to ontobdc-dev
  shared/      ontologies, parameters, capabilities
test/          e2e, machine, check, capability, storage
docs/architecture/capability-parameter-resolution.md
```

The only document under `docs/` is `docs/architecture/capability-parameter-resolution.md`. `ontobdc dev` generates further CLI docs when `ontobdc-dev` is installed. The documentation scope declared in `pyproject.toml` is the current CLI command surface, with source `https://ontobdc.org/`.

## Tests

From this repository, with this checkout on `PYTHONPATH` so subprocesses import this tree:

```bash
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q test/e2e
```

How the end-to-end runner works, and what `test/e2e/annotate` covers, is in [test/e2e/README.md](test/e2e/README.md) and [test/e2e/annotate/README.md](test/e2e/annotate/README.md).

## Related repositories

| Repository | Role |
|---|---|
| [infobim-wip](https://github.com/EliasMPJunior/infobim-wip) | InfoBIM CLI (`infobim` on PyPI) and engine on top of this package. |
| [ontobdc-wip](https://github.com/EliasMPJunior/ontobdc-wip) | This engine. |
| [ontobdc-view](https://github.com/EliasMPJunior/ontobdc-view) | View and dDock CLI that `ontobdc view` and `ontobdc ddock` forward to. |
| [ontobdc-ddock](https://github.com/EliasMPJunior/ontobdc-ddock) | Application shell. |
| [databim.tech](https://github.com/EliasMPJunior/databim.tech) | Web addon `org.infobim`. |
| [ontobdc-addon](https://github.com/EliasMPJunior/ontobdc-addon) | Annotation, productivity and brasibim addons. |
| [brasibim](https://github.com/EliasMPJunior/brasibim) | Django server. |
| [ontobdc-a3](https://github.com/EliasMPJunior/ontobdc-a3) | Package behind `ontobdc a3`. |
| [ontobdc-dev](https://github.com/EliasMPJunior/ontobdc-dev) | Package behind `ontobdc dev`. |
| [ontobdc-doc](https://github.com/EliasMPJunior/ontobdc-doc) | Documentation site sources. |

IDS validation, merge (by spatial node, by class, and `--direct`), discipline assignment and buildingSMART Data Dictionary (bsDD) integration are not commands in this repository.

## License

[Apache License 2.0](LICENSE).
