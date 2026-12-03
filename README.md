# aer-IFS

Compute aerosol optical properties maps based on [ECMWF IFS](https://www.ecmwf.int/en/forecasts/documentation-and-support/changes-ecmwf-model) forecasts.
- Lidar Ratio (LR)
- Mass to Extinction Coefficient (MEC)

Computation methodology:
- We get the IFS forecasts data of **aerosol optical depth** at 550 nm ($\tau_i$) for the different chemical components.
- We get the IFS forecasts data of **relative humidity**.
- Since the species mass is not provided in the model output, the column mass of each species is retrieved from its AOD and mass extinction coefficient $k_i$: $M_i = \tau_i / k_i(550)$.
- The extinction of each species at wavelength $\lambda$ is $\tau_i(\lambda) = \tau_i \cdot k_i(\lambda) / k_i(550)$, and its backscatter is $\tau_i(\lambda) / LR_i(\lambda)$.
- Extinction and backscatter being additive, the total LR is the **extinction-weighted harmonic mean** of the species LR: $LR = \sum_i \tau_i(\lambda) / \sum_i \left(\tau_i(\lambda) / LR_i(\lambda)\right)$.
- The total MEC is the **mass-weighted mean** of the species MEC: $MEC = \sum_i M_i k_i(\lambda) / \sum_i M_i$.

All species properties are evaluated for different RH values.

Individual aerosol LR and MEC are taken from the [IFS 49R1](aer_ifs/config/aerosol_ifs_49R1_20230725.nc) input configuration file. For each species, a [specific column](aer_ifs/config/species_column.json) is selected, which might correspond to a specific range bins or according to the given literature reference.
 
## example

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

## get started

### 1. clone repo
```
git clone https://github.com/AugustinMortier/aer-ifs.git
```

### 2. install
- via uv
```
uv venv
uv sync # --dev or --no-dev
source .venv/bin/activate
```

- via pip/pipx
```
pip install .
```

> [!NOTE]
> You can also install lr-ifs with this one liner:
> ```
> pip install "git+ssh://git@github.com/AugustinMortier/aer-ifs.git"
> ```

## how to use
Compute LR and MEC for the 2024-09-26

```
aer-ifs --date 2024-09-26
```

This will create into `output_path` (default: `./data/`):
- `{yyyy}/{mm}/lr_ifs-{yyyymmdd}.nc`: netcdf file which contains the computed LR and MEC.
- `{yyyy}/{mm}/lr_ifs-{yyyymmdd}.json` (if `aprofiles` option enabled (default)): json file which contains, for each E-PROFILE station available and for the selected day, the corresponding IFS-LR and IFS-MEC.

## limitations
- Only **one value per day** is computed at the moment and corresponds to **00:00:00Z**.
- The speciated AOD (dust, sea salt and nitrate bins) are only available in the 00UTC `4vpro` IFS files. The 12UTC `o-suite` files only provide total dust, sea salt and nitrate AOD, so the computation fails if the `4vpro` file is missing for the requested date.
- Only **one value per column** is computed at the moment. Only the surface RH is considered for the calculation.
- The species mass and extinction at $\lambda$ are retrieved from the AOD at 550 nm assuming the selected RH, whereas the model AOD was computed with the model's own RH profile. This is approximate for hydrophilic species.
- The **desert dust LR** from the IFS configuration file appear unrealistic compared to observations (e.g. ~6.7 sr at 532 nm for bin 2, while dust LR is typically 40-55 sr), likely because they are computed for spherical particles. The non-sphere scaled dust columns only change the MEC (~6%) and not the LR. LR in dust-dominated situations should therefore be used with caution.
