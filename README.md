<img alt="TysirAI logo" src="https://raw.githubusercontent.com/tysirai/.github/main/profile/logo.svg" width="72">

# TysirAI catalog

The core catalog of [TysirAI](https://github.com/tysirai/tysirai): the details of datasets and
models, kept outside the code and the package.

| Folder | Content |
|---|---|
| `datasets/` | Dataset cards (`<name>/card.yaml`), with their splits files and manifests, and optionally `evidence.yaml`: the address, the date and the SHA-256 of the license text that was read, and `clusters.tsv`: the slide or the image of each sample, when the sample id does not name it. A card of the format `dataset-card/3` also has `files.yaml` (the folder tree, and where each label is read), `manifests/` (the list of the files, by size and code), `protocols.yaml` (the protocols of this dataset) and `copies.tsv.gz` (groups of the same photo). An earlier version of a card stays in a sub-folder with its name (`UTKFace/v1/card.yaml`), so the protocols and runs on it still work. `check.yaml`, when there is one, is the comparison with the original files. No data. |
| `benchmarks/<domain>/` | Benchmarks, `<name>-<version>.yaml`: named and cited splits of one dataset (official parts or files of sample ids), with their split files. |
| `protocols/<pack>/` | Evaluation protocols, `<name>-<version>.yaml`, and their prefix graphs. |
| `boards/` | Leaderboard specifications. |
| `configs/<pack>/` | Graph configurations of the published models of the zoo. |
| `models/<name>/evidence.yaml` | Evidence of the license terms of a published model. Its card is in the repository of the model. |
| `stacks/` | Stacks (empty for now). |
| [`names.yaml`](names.yaml) | The old names of renamed cards, the versions of a card with the same samples, and the datasets made from another one. A card has the name of its dataset, whatever the task; an old name still finds its card (TysirAI 0.1.8 and later). |
| [`tasks.yaml`](tasks.yaml) | The tasks: one name per task, with its input modalities, a definition and the tasks it is easily confused with. The literature tables ([tysirai/literature](https://github.com/tysirai/literature)) use these names; the cards and protocols here take them in a later step. |
| [`modalities.yaml`](modalities.yaml) | The modalities that a task can name as its input, each with the named axes of one sample. |

`catalog.yaml` marks the root (`schema: catalog/1`).

## 1. Use

The package fetches the catalog through its hosts at the first use and keeps it in the cache:

```bash
tysirai catalog status     # the setting, the version in use and the latest version
tysirai catalog refresh    # move to the latest version
```

In `~/.tysirai/config.yaml` (or with `TYSIRAI_CATALOG`):

```yaml
catalog: tysirai/catalog                # the latest version (default)
catalog: tysirai/catalog@v1             # a pinned version
catalog: file:///path/to/catalog        # a local clone of this repository
```

A run records the catalog version it used.

## 2. Changes

1. Changes come by pull request and are checked by CI (`python scripts/check.py`: every card,
   protocol and board loads, and every protocol finds its datasets, splits and labels).
2. A change of a protocol that changes a number is a new version of the protocol, never an edit.
   A new name of a dataset changes no number: it is corrected in the protocols and benchmarks, and the old
   name goes to `names.yaml`.
3. Each merge to `main` is published as a new version (`v1`, `v2`, ...) on Hugging Face,
   [huggingface.co/tysirai/catalog](https://huggingface.co/tysirai/catalog).

## 3. License

Apache-2.0. The cards describe datasets; they do not grant any right on them. The terms of each
dataset are in its card.
