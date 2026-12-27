# Battery Day-Ahead Optimization

Dispatch optimization of a battery storage on the German day-ahead market and in frequency containment reserve (FCR). For every quarter-hour of one year the model decides when the battery charges and discharges, and how much power it reserves for FCR.

- Real, publicly available time series: quarter-hourly day-ahead prices and FCR capacity prices
- The model is built in three steps: LP, MILP with wear cost, MILP with FCR
- Written in Python with Pyomo and solved with the open-source solver HiGHS

The results and the comparison of the models are in [`02_model_evaluation.ipynb`](02_model_evaluation.ipynb). The sensitivity, a test with a naive price forecast and the conclusion are in [`03_sensitivity_and_forecast.ipynb`](03_sensitivity_and_forecast.ipynb).

## Mathematical Formulation

The mathematical formulation of all three models is stored in a separate file: [`model_formulation.md`](model_formulation.md).

- One section per model: LP, MILP, MILP with FCR
- Each section only shows what is new compared with the model before
- The tables link every symbol to the name of the parameter in the code

## Structure

```
01_data_prep.ipynb                 Load and check the raw data, save one quarter-hourly table
02_model_evaluation.ipynb          Solve the models, plot the dispatch, compare the models
03_sensitivity_and_forecast.ipynb  Sensitivity, naive price forecast, conclusion
model_formulation.md               Mathematical formulation of the three models
models/lp_model.py                 Model 1: LP
models/milp_model.py               Model 2: MILP with binary variable and wear cost
models/milp_w_fcr_model.py         Model 3: MILP with FCR
modules/evaluation.py              Functions used by the second and third notebook
path_setup.py                      Project folder without a fixed path
figures/                           Plots saved by the second and third notebook
test/test_python_setup.py          Small test of the environment and the solver
```

## How to Run

The project uses [uv](https://docs.astral.sh/uv/) and Python 3.12.

1. Install the dependencies: `uv sync`
2. Download the raw data from the sources listed under [Data](#data) and put the files into the folder `data/`
3. Run the three notebooks in order. Together they take about five to ten minutes

### Notes on the notebooks

- `01_data_prep.ipynb` is stored without outputs, because it shows rows of the raw data. To see the outputs, run the notebook with your own copy of the data.
- `02_model_evaluation.ipynb` and `03_sensitivity_and_forecast.ipynb` are stored with outputs.
- For another period, change the file name `FILE_DA` and the dates `START` and `END`. The data have to start at least seven days before the evaluated period, because the naive forecast uses the prices of the week before.

## Model System

The prices are real and used unchanged. The battery is an example system and does not represent a real plant. All its parameters are assumptions and are listed below with their source.

The evaluated period is 1 November 2025 to 31 October 2026. The German day-ahead market has traded in quarter-hours [since 1 October 2025](https://www.smard.de/en/15-minute-wholesale-prices-available-218078), so this is one full year with the same product. October 2025 is only used for the naive forecast.

## Assumptions and Parameters

### Battery

Every value has a source, is calculated or is marked as own assumption. The links lead to the entry under [Literature](#literature).

| Parameter | Value | Source and reasoning |
|---|---|---|
| Charge and discharge power | 10 MW | Own assumption: round size, results are easy to convert to 1 MW |
| Storage capacity | 20 MWh (2 h) | Own assumption: 2 h storage. [DEA, p. 171](#dea): 2 to 6 h suit most applications |
| Round-trip efficiency | 85 % | [DEA, p. 169](#dea): typically 80 to 90 %, middle of the range used |
| Storage cost | 100,000 EUR/MWh | [DEA, p. 183, table 14](#dea): energy component of a 2 h system in 2025 |
| Full cycles | 8,000 | [DEA, p. 164, table 1](#dea): 4,000 to 12,000 for LFP cells. Own assumption: middle of the range |
| Wear cost | 12.5 EUR per MWh discharged | Calculated: storage cost / full cycles, see [`model_formulation.md`](model_formulation.md#model-2-milp) |
| Storage level at the start and end of each day | 50 % | Own assumption: keeps the days independent and leaves room for FCR in both directions |

### FCR

| Parameter | Value | Source and reasoning |
|---|---|---|
| Battery power per MW of FCR | 1.25 MW | [TSOs, p. 69, formula 3.9](#tsos): the extra 25 % allow recharging while FCR is delivered |
| Energy kept free at the bottom and top per MW of FCR | 1/3 h | [TSOs, p. 68, formulas 3.7 and 3.8](#tsos): permitted range of the storage level |
| Product | 4-hour blocks, whole MW | [Amprion](#amprion): minimum bid and bid increment of 1 MW. [Data](#data): one price per 4-hour block |

### Simplifications

- All prices are known in advance (perfect foresight), except in the test with the naive forecast
- The FCR auction takes place before the day-ahead auction, but the model decides on both at the same time
- Energy and wear of FCR activations are neglected
- Trading on the day-ahead market with the power that is not reserved for FCR is assumed to be allowed
- The battery does not influence the prices
- Every cycle causes the same wear, no ageing without use, no standby losses
- No intraday market, no aFRR, no grid charges, levies or taxes

## Data

The raw data are not part of the repository. They are expected in the folder `data/`.

| Data | Source | Note |
|---|---|---|
| Day-ahead power prices DE/LU, quarter-hourly | [SMARD.de](https://www.smard.de/home/downloadcenter/download-marktdaten/), Markt → Großhandelspreise, resolution "Viertelstunde", CSV | Source: Bundesnetzagentur \| SMARD.de. [Terms of use](https://www.smard.de/en/datennutzung): CC BY 4.0, licensing of the wholesale prices under review |
| FCR capacity prices, 4-hour blocks | [regelleistung.net](https://www.regelleistung.net/apps/datacenter/tendering-files/?productTypes=FCR&markets=CAPACITY&fileTypes=RESULTS), one file "RESULT_OVERVIEW" per month, XLSX | Published by the transmission system operators. The price for Germany is used |

## Literature

- <a id="dea"></a>**DEA:** Danish Energy Agency, [Technology Data – Energy Storage](https://ens.dk/media/6588/download), version 0011, chapter 180 "Lithium-ion Batteries for Grid-Scale Storage"
- <a id="tsos"></a>**TSOs:** 50Hertz, Amprion, TenneT, TransnetBW, [Präqualifikationsbedingungen für FCR, aFRR und mFRR in Deutschland](https://www.regelleistung.net/cdn/files/64507326-b71c-41b0-cdb6-08df1e03d14c/pq-bedingungen-2026_10_07.pdf), version 1.06, 7 October 2026
- <a id="amprion"></a>**Amprion:** [Balancing Capacity in Germany](https://www.amprion.net/Energy-Market/Market-Platform/Control-Energy/)
