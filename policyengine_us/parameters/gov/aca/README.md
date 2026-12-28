# Affordable Care Act

## County silver benchmarks

`slcsp_age_0` uses the monthly age-40 premium for essential health benefits
(EHB) in `../hhs/medicaid/geography/aca_county_slcsp.csv`. Starting in 2026,
a household outside dataset simulations gets this price when it supplies a
covered county's name or FIPS code for the year, unless it sets a different
rating area. Any other household keeps the rating-area parameter. Reforms to
area cells affect only those households. A benchmark used to estimate spending can
omit charges for benefits outside EHB.

To reproduce the table, put the original files listed in
`policyengine_us/tools/aca/sources.csv` under their manifest filenames in a
single directory. Run the following from the project root with openpyxl and
Poppler's pdftotext available.

```sh
python policyengine_us/tools/aca/build_county_slcsp.py SOURCE_DIRECTORY
```

The builder checks SHA-256 digests, then uses published EHB rates for Pennie
and Access Health CT. It ranks adult silver offers for HealthCare.gov,
Georgia Access and Covered California by EHB premium, rounding half up to
cents before ranking. Plans at the same price occupy separate places.
The Georgia audit uses cents, including in its ZIP comparisons. Variable
plan counts and IDs stay blank on county aggregates.

The table excludes ZIP-dependent prices, Alaska and Nebraska. California
and Connecticut have 2026 observations only. For a refresh, update the
manifest, year range and source readers, check the area corrections and
revisit exclusions. Advance the last source year in `slcsp_age_0` after
verifying coverage. Later years use only the last vintage, grown by the
benchmark index. The area parameter already carries its own adjustment.
