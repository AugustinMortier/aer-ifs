import json
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List

import xarray as xr

import aer_ifs.io.ifs as ifs


class Store(str, Enum):
    storeA = "storeA"
    storeB = "storeB"


def get_config(store: Store) -> dict:
    # hardcode metproduction files
    if store.value == "storeA":
        metproduction_path = "/lustre/metproductionA"
    elif store.value == "storeB":
        metproduction_path = "/lustre/metproductionB"
    return {
        "paths": {
            "ifs_od": f"/lustre/{store.value}/project/fou/kl/CAMS2_35b/cifs-model",
            "ifs_rh_metproduction": f"{metproduction_path}/products/ecmwf/nc",
            "ifs_rh_archive": f"/lustre/{store.value}/project/fou/kl/CAMS2_35b/cifs-model",
            "epro": f"/lustre/{store.value}/project/fou/kl/ceilometer/e-profile",
        },
        "filenames": {
            "ifs_od_00UTC": f"YYYYMMDD_cIFS-00UTC_4vpro_surface.nc",
            "ifs_od_12UTC": f"YYYYMMDD_cIFS-12UTC_o-suite_surface.nc",
            "ifs_rh_metproduction": f"ec_atmo_0_1deg_YYYYMMDDT180000Z_pl.nc",
            # "ifs_rh_archive": f"YYYYMMDD_cIFS-00UTC_4vpro_pl1000.nc",
            "ifs_rh_archive_00UTC": f"YYYYMMDD_cIFS-00UTC_4vpro_pl1000.nc",
            "ifs_rh_archive_12UTC": f"YYYYMMDD_cIFS-12UTC_4vpro_pl1000.nc",
        },
        "vars": [
            "amaod550",
            "bcaod550",
            "aeroddus",
            "aeroddum",
            "aeroddul",
            "aerodnif",
            "aerodnic",
            "omaod550",
            "aerodsss",
            "aerodssm",
            "aerodssl",
            "suaod550",
        ],
        "wavelengths": [1064, 910, 905, 532],
        "rhs": [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
    }


def get_aerosol_properties() -> dict:
    # read aerosol_properties.json files
    f = open(Path(Path(__file__).parent, "config", "aerosol_properties.json"))
    return json.load(f)


def get_species_column() -> dict:
    # read species_column.json files
    f = open(Path(Path(__file__).parent, "config", "species_column.json"))
    return json.load(f)


def merge_ifs(od: xr.DataArray, rh: xr.DataArray) -> xr.DataArray:
    # regrid rh on od
    rh_regridded = rh.interp(latitude=od.latitude, longitude=od.longitude)
    return xr.merge([od, rh_regridded])


def ifs_species_lr(species, wav, rh) -> float:
    # return lr for a given species at a given wavelength and rh
    species_column = get_species_column()
    aer_properties = ifs.get_aer_properties()
    i_closest_wav = abs(aer_properties.wavelength.data * 1e9 - wav).argmin()
    i_closest_rh = abs(aer_properties.relative_humidity.data * 1e4 - rh).argmin()

    type = species_column[species]["type"]
    column = species_column[species]["column"]
    if type == "hydrophilic":
        lr = aer_properties[f"lidar_ratio_{type}"][column - 1][i_closest_rh][
            i_closest_wav
        ].data
    elif type == "hydrophobic":
        lr = aer_properties[f"lidar_ratio_{type}"][column - 1][i_closest_wav].data
    return float(lr)


def compute_lr(
    ds: xr.DataArray, vars: List[str], wavs: List[int], rhs: List[int]
) -> xr.DataArray:

    # Per-species extinction and backscatter for each 'wav', 'rh' and 'species'
    ext = xr.DataArray(
        dims=("wav", "rh", "species", "latitude", "longitude"),
        coords={
            "wav": wavs,
            "rh": rhs,
            "species": vars,
            "latitude": ds["latitude"],
            "longitude": ds["longitude"],
        },
    )
    bsc = xr.zeros_like(ext)

    # Extinction at wav is scaled from the species AOD at 550 nm:
    # ext_i = tau_i * k_i(wav) / k_i(550), and bsc_i = ext_i / LR_i.
    # Extinction and backscatter are additive, so LR = sum(ext_i) / sum(bsc_i)
    for rh in rhs:
        for var in vars:
            k550 = ifs_species_mec(var, 550, rh)
            for wav in wavs:
                e = ds[var] * ifs_species_mec(var, wav, rh) / k550
                ext.loc[dict(wav=wav, rh=rh, species=var)] = e
                bsc.loc[dict(wav=wav, rh=rh, species=var)] = e / ifs_species_lr(
                    var, wav, rh
                )

    lr_total = ext.sum(dim="species") / bsc.sum(dim="species")

    # Assign attributes to the total lidar ratio
    lr_total = lr_total.assign_attrs({"long_name": "Total Lidar Ratio", "units": "sr"})

    # Add the computed lr_total to the dataset
    ds["lr"] = lr_total

    return ds


def ifs_species_mec(species, wav, rh) -> float:
    # return mec for a given species at a given wavelength and rh
    species_column = get_species_column()
    aer_properties = ifs.get_aer_properties()
    i_closest_wav = abs(aer_properties.wavelength.data * 1e9 - wav).argmin()
    i_closest_rh = abs(aer_properties.relative_humidity.data * 1e4 - rh).argmin()

    type = species_column[species]["type"]
    column = species_column[species]["column"]
    if type == "hydrophilic":
        lr = aer_properties[f"mass_ext_{type}"][column - 1][i_closest_rh][
            i_closest_wav
        ].data
    elif type == "hydrophobic":
        lr = aer_properties[f"mass_ext_{type}"][column - 1][i_closest_wav].data
    return float(lr)


def compute_mec(
    ds: xr.DataArray, vars: List[str], wavs: List[int], rhs: List[int]
) -> xr.DataArray:

    # Per-species extinction (M_i * k_i) for each 'wav', 'rh' and 'species'
    mec = xr.DataArray(
        dims=("wav", "rh", "species", "latitude", "longitude"),
        coords={
            "wav": wavs,
            "rh": rhs,
            "species": vars,
            "latitude": ds["latitude"],
            "longitude": ds["longitude"],
        },
    )

    # Species column mass is not provided by the model, so it is retrieved
    # from the species AOD at 550 nm: M_i = tau_i / k_i(550).
    # The total MEC is then mass-weighted: sum(M_i * k_i(wav)) / sum(M_i)
    mass = xr.zeros_like(mec)
    for rh in rhs:
        for var in vars:
            m = ds[var] / ifs_species_mec(var, 550, rh)
            for wav in wavs:
                mass.loc[dict(wav=wav, rh=rh, species=var)] = m
                mec.loc[dict(wav=wav, rh=rh, species=var)] = (
                    m * ifs_species_mec(var, wav, rh)
                )

    # Total MEC for each wav and rh, converted from m2 kg-1 to m2 g-1
    mec_total = mec.sum(dim="species") / mass.sum(dim="species") * 1e-3

    # Assign attributes to the total MEC
    mec_total = mec_total.assign_attrs(
        {"long_name": "Total Mass Extinction Coefficient", "units": "m2 g-1"}
    )

    # Add the computed mec_total to the dataset
    ds["mec"] = mec_total

    return ds


def get_closest_station_values(
    ds: xr.DataArray, station_lat: float, station_lon: float
) -> xr.DataArray:
    # Use the sel method with the nearest option to get the closest values
    coloc_ds = ds.sel(latitude=station_lat, longitude=station_lon, method="nearest")
    return coloc_ds


def find_closest_index(arr, target):
    return min(range(len(arr)), key=lambda i: abs(arr[i] - target))


def collocated_dict(ds_ifs: xr.DataArray, dict_apro: dict, vars: List[str]) -> dict:
    # fill up aer_ifs dictionary with closest lr value at right wavelength
    aer_ifs = {}
    for station in dict_apro:
        coloc_ds = get_closest_station_values(
            ds_ifs,
            dict_apro[station].get("station_latitude"),
            dict_apro[station].get("station_longitude"),
        )
        station_wavelength = int(dict_apro[station].get("l0_wavelength"))
        data_dict = {}
        for var in vars:
            data_dict[var] = round(float(coloc_ds[var].data), 4)

        # get index for wavelength
        wavs = coloc_ds["wav"].data
        iwav = wavs.tolist().index(station_wavelength)

        # get index for closest rh
        rhs = coloc_ds["rh"].data
        rh = coloc_ds["relative_humidity_pl"].data
        irh = find_closest_index(rhs, rh)

        aer_ifs[station] = {
            "data": data_dict,
            "lr": round(float(coloc_ds["lr"][iwav][irh].data), 2),
            "mec": round(float(coloc_ds["mec"][iwav][irh].data), 2),
        }

    # add some attributes
    aer_ifs["attributes"] = {
        "default": {"lr": 50, "mec": None},
        "date": datetime.today().strftime("%Y-%m-%d"),
    }
    return aer_ifs
