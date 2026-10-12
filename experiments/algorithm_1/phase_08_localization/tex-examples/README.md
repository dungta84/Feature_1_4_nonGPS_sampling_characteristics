# tex-examples

LaTeX version of the CGAL / SABD experiments (synthetic forest, Can Gio image E0–E3,
crop / rotate / resize test).

```
make_tex_tables.py                 reads ../examples/output*/ and writes tables/, macros.tex, figures/
macros.tex                         every number quoted in the text (auto-generated)
tables/*.tex                       booktabs tables (auto-generated)
figures/*.png                      copied from ../examples/output*/
sections/numerical_experiments.tex the section text (English, manuscript numbering)
main.tex / main.pdf                standalone document
```

Rebuild after re-running the experiments:

```bat
python make_tex_tables.py
latexmk -pdf main.tex
```

Into the manuscript: copy `macros.tex`, `tables/`, `figures/`, `sections/`; add
`\input{macros}` to the preamble (packages: amsmath, amssymb, graphicx, booktabs) and
`\input{sections/numerical_experiments}` where the section belongs. References such as
"Theorem 9.6" or "(5.5)" are written as plain numbers of the current manuscript draft;
replace them with `\ref{}` to your own labels when merging.
