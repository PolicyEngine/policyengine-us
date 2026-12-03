"""Load household datasets to exercise reconciliation outside the YAML builder."""

from inspect import signature
from io import StringIO
from pathlib import Path

import pandas as pd
import pytest
import yaml
from policyengine_core.data import Dataset
from policyengine_core.periods import period

from policyengine_us import Simulation
from policyengine_us.model_api import Reform
from policyengine_us.variables.household.demographic.geographic.in_nyc import (
    in_nyc as BaselineInNYC,
)

NASSAU, EARLIER_COUNTY, ALAMEDA, MIXED, EXPORT, AGREEING, _ = yaml.safe_load(
    Path(__file__).with_name("state_assignment.yaml").read_text()
)


class AllNYC(Reform):
    def apply(self):
        class in_nyc(BaselineInNYC):
            def formula(household, period, parameters):
                return household.filled_array(True)

        self.update_variable(in_nyc)


def load_case(case, *, overrides=None, drop=(), reform=None):
    year = case["period"]
    columns = {name: value for name, value in case["input"].items() if name not in drop}
    columns.update(overrides or {})
    inputs = {
        f"{name}__{when}": observation
        for name, value in columns.items()
        for when, observation in (
            value.items() if isinstance(value, dict) else [(year, value)]
        )
    }
    count = max((len(v) for v in inputs.values() if isinstance(v, list)), default=1)
    frame = pd.DataFrame({"person_id": range(1, count + 1)})
    for key in ("household", "tax_unit", "spm_unit", "family", "marital_unit"):
        frame[f"{key}_id"] = frame["person_id"]
    return Simulation(
        dataset=Dataset.from_dataframe(frame.assign(**inputs), year), reform=reform
    )


def check_outputs(simulation, case):
    for name, value in case["output"].items():
        for when, expected in (
            value.items() if isinstance(value, dict) else [(case["period"], value)]
        ):
            actual = simulation.calculate(name, when)
            if hasattr(actual, "decode_to_str"):
                actual = actual.decode_to_str()
            assert actual.tolist() == (
                expected if isinstance(expected, list) else [expected]
            ), (name, when)


@pytest.mark.parametrize("county", [{}, {"county": "LOS_ANGELES_COUNTY_CA"}])
def test_valid_nassau_county_survives_stale_tract(county):
    check_outputs(
        load_case(NASSAU, overrides={"tract_geoid": "06037101110", **county}), NASSAU
    )


def test_earlier_year_keeps_observed_county():
    check_outputs(
        load_case(EARLIER_COUNTY, overrides={"county": {"2026": "KINGS_COUNTY_NY"}}),
        EARLIER_COUNTY,
    )


@pytest.mark.parametrize("column", ["county", "county_str"])
def test_alameda_fallback_cannot_establish_residence(column):
    simulation = load_case(
        ALAMEDA,
        drop=("county", "county_is_imputed"),
        overrides={column: "KINGS_COUNTY_NY"},
    )
    check_outputs(simulation, ALAMEDA)


@pytest.mark.parametrize("first_in_nyc", [False, True])
def test_reform_and_baseline_recompute_their_own_flags(first_in_nyc):
    simulation = load_case(
        MIXED,
        overrides={
            "county": ["LOS_ANGELES_COUNTY_CA", "KINGS_COUNTY_NY"],
            "in_nyc": [first_in_nyc, True],
        },
        reform=AllNYC,
    )
    assert simulation.calculate("in_nyc", 2025).tolist() == [True, True]
    check_outputs(simulation.baseline, MIXED)


def test_county_survives_period_export():
    simulation = load_case(EXPORT, drop=("county_fips",))
    assert {
        "county",
        "county_str",
    } <= simulation.tax_benefit_system.source_input_variables
    if "period" in signature(Simulation.to_input_dataframe).parameters:
        exported = simulation.to_input_dataframe(period=2025)
        assert "county__2025" in exported
        csv = pd.read_csv(StringIO(exported.to_csv(index=False)))
        check_outputs(Simulation(dataset=Dataset.from_dataframe(csv, 2025)), EXPORT)


def test_agreeing_state_inputs_stay_recorded():
    simulation = load_case(AGREEING)
    check_outputs(simulation, AGREEING)
    for name in AGREEING["output"]:
        holder = simulation.get_holder(name)
        assert holder.get_input_periods(simulation.branch_name) == [period(2025)]
