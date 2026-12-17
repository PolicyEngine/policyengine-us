`household_income_decile` and `spm_unit_income_decile` now return 0 (or -1 for negative household income) when total weights are zero instead of dividing by zero in `decile_rank()`.
