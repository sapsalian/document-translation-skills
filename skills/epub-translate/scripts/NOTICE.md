`epub_workplan.py` and `epub_reuse_audit.py` come from the project's earlier ChatGPT EPUB skill (same author, same MIT license).

`epub_reuse_audit.py` was changed in one place: markers that assembly sets for the target language (`lang`, `dir`, SVG `direction`, spine `page-progression-direction`) are ignored in the structure comparison, because translating into a right-to-left language changes them.
