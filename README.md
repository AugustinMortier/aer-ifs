# aer-IFS

`aer-ifs` computes global aerosol lidar ratio (LR) and mass extinction coefficient (MEC) maps from [ECMWF IFS](https://www.ecmwf.int/en/forecasts/documentation-and-support/changes-ecmwf-model) forecast data.

## Features

- Computes aerosol LR in sr and MEC in m2 g-1.
- Supports 1064, 910, 905, and 532 nm wavelengths.
- Evaluates results at relative humidity values from 0% to 100%.
- Writes NetCDF gridded output.
- Optionally extracts values for E-PROFILE stations and writes them to JSON.

## Method

The computation uses speciated aerosol optical depth (AOD) at 550 nm ($\tau_i$) and relative humidity from IFS forecast data.

- Species mass is derived from AOD and mass extinction coefficient $k_i$: $M_i = \tau_i / k_i(550)$.
- Extinction at wavelength $\lambda$ is $\tau_i(\lambda) = \tau_i \cdot k_i(\lambda) / k_i(550)$.
- Backscatter is $\tau_i(\lambda) / LR_i(\lambda)$.
- Total LR is the extinction-weighted harmonic mean: $LR = \sum_i \tau_i(\lambda) / \sum_i \left(\tau_i(\lambda) / LR_i(\lambda)\right)$.
- Total MEC is the mass-weighted mean: $MEC = \sum_i M_i k_i(\lambda) / \sum_i M_i$.

Individual aerosol properties are taken from the [IFS 49R1 configuration](aer_ifs/config/aerosol_ifs_49R1_20230725.nc). A [species-column mapping](aer_ifs/config/species_column.json) assigns each IFS species to the corresponding property column.
 
## Example

```
aer-ifs --date 2026-06-01
```
### LR
<figure>
  <div float="left">
    <img src="examples/lr-1064nm-rh30-20260601.png" width="49%">
    <img src="examples/lr-1064nm-rh80-20260601.png" width="49%">
  </div>
  <figcaption>IFS LR - 2026-06-01 - 1064 nm</figcaption>
</figure>

### MEC
<figure>
  <div float="left">
    <img src="examples/mec-1064nm-rh30-20260601.png" width="49%">
    <img src="examples/mec-1064nm-rh80-20260601.png" width="49%">
  </div>
  <figcaption>IFS MEC - 2026-06-01 - 1064 nm</figcaption>
</figure>

## Get started

### 1. Clone the repository

```bash
git clone https://github.com/AugustinMortier/aer-ifs.git
cd aer-ifs
```

### 2. Install

Using uv:

```bash
uv venv
uv sync
source .venv/bin/activate
```

Using pip:

```bash
pip install .
```

> [!NOTE]
> You can install directly from GitHub with SSH:
>
> ```bash
> pip install "git+ssh://git@github.com/AugustinMortier/aer-ifs.git"
> ```

## How to use

Compute LR and MEC for 2024-09-26:

```bash
aer-ifs --date 2024-09-26
```

By default, output is written below `./data/{yyyy}/{mm}/`:

- `aer_ifs-{yyyymmdd}.nc`: gridded LR and MEC data.
- `aer_ifs-{yyyymmdd}.json`: LR and MEC collocated with available E-PROFILE stations. This file is created when `--aprofiles` is enabled (the default).

Common options:

- `--date YYYY-MM-DD`: computation date; defaults to today.
- `--output PATH`: output directory; defaults to `./data/`.
- `--store {storeA|storeB}`: Lustre store used for input and E-PROFILE paths; defaults to `storeB`.
- `--aprofiles / --no-aprofiles`: enable or disable E-PROFILE station colocation.
- `--verbose`: show progress messages.

Run `aer-ifs --help` for the complete command-line interface.

## Requirements

- Python 3.10 or newer.
- Access to the configured Lustre IFS aerosol AOD, relative humidity, and E-PROFILE data.

## Limitations

- Only **one value per day** is computed at the moment and corresponds to **00:00:00Z**.
- Only **one value per column** is computed at the moment. Only the surface RH is considered for the calculation.
- The species mass and extinction at $\lambda$ are retrieved from the AOD at 550 nm assuming the selected RH, whereas the model AOD was computed with the model's own RH profile. This is approximate for hydrophilic species.
- The **desert dust LR** from the IFS configuration file appear unrealistic compared to observations (e.g. ~6.7 sr at 532 nm for bin 2, while dust LR is typically 40-55 sr), likely because they are computed for spherical particles. The non-sphere scaled dust columns only change the MEC (~6%) and not the LR. LR in dust-dominated situations should therefore be used with caution.
