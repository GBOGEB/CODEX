# Input

`Addendum_master.md` and `Addendum_master.json` here, `Book_Master.md`, and the chapter files in `book_md/` are **generic twins**: they keep the lines, numbering, tables and links of the real requirement text and none of its wording. Tools and tests can use them as they are. They are not contract evidence.

- The originals are in the private project repository. Line numbers match, so line 120 here stands for line 120 there.
- For a contractual run, pass an original to the ingestion engine: `python federation_runtime/engines/qplant_contractual_ingestion.py --source <file> --docs-baseline <dir> --docs-rtm <dir> --output-dir <dir>`, with every folder outside this repository.
- To rebuild after a source change: `python tools/generic_text_twin.py --from <folder with the originals> --write`. CI refuses any text here that is not generic.
