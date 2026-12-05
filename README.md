# bps-layout-check

Check US Census Building Permits Survey county and place file layouts offline.

[![Checks](https://github.com/bde-labs/bps-layout-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/bps-layout-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

This engineering demo checks file layouts offline. All sample rows are invented, including Testville County, Sampleton County, FIPS 99-001 and 99-003, and the places. Permit counts are counts. This tool gives no prices, rates, or market advice.

The layouts were read from Census files published on November 25, 2026 and re-read on December 1, 2026. They may change, including at the February 24, 2027 combined place-file republication. Census documentation governs.

Census sources: [county files](https://www2.census.gov/econ/bps/County/), [place files](https://www2.census.gov/econ/bps/Place/), [combined regions](https://www2.census.gov/econ/bps/Place/Combined%20Regions/), [program documentation](https://www.census.gov/construction/bps/index.html), [training transcript](https://www2.census.gov/about/training-workshops/2021/2021-08-25-building-permit-tool-transcript.pdf), [redesign FAQ](https://www.census.gov/construction/pdf/soc_redesign_2027_faqs.pdf), and [publication notice](https://www2.census.gov/econ/bps/Place/Combined%20Regions/notice%2011-25-26.txt).

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing on your own layout file
uvx --from git+https://github.com/bde-labs/bps-layout-check bps-layout-check path/to/county.txt

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/bps-layout-check
bps-layout-check path/to/county.txt

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/bps-layout-check.git && cd bps-layout-check
python3 -B -m bps_layout_check samples/county_clean.txt
```

The bundled sample exits 0 and prints:

```
samples/county_clean.txt:1 layout info: detected layout: county
samples/county_clean.txt:0 totals info: estimated_units=29 reported_units=20 imputed_share=31.0%
summary: samples/county_clean.txt layout=county errors=0 warnings=0 infos=2
```

## Run

Run from this directory with Python 3.9 or newer:

```sh
python3 -B -m bps_layout_check samples/county_clean.txt
python3 -B -m bps_layout_check --json --month samples/county_month.txt --ytd samples/county_ytd_bad.txt
python3 -B -m bps_layout_check --place samples/place_a_bom.txt --county samples/county_108.txt
bash check
```

Exit status 0 means no errors, 1 means rule errors, and 2 means a usage or fatal file error. Comparisons exclude duplicated county keys. Options `--month` and `--ytd` must be paired. Options `--place` and `--county` must be paired.

## Contributing

Bug reports, sanitized layout fixtures, and rule ideas are welcome. Open an [issue](https://github.com/bde-labs/bps-layout-check/issues) or start a [discussion](https://github.com/bde-labs/bps-layout-check/discussions). Run `bash check` from the repository root to verify all tests offline.
