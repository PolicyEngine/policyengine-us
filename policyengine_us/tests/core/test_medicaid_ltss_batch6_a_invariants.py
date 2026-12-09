"""Regression checks for the opt-in Medicaid LTSS financial-threshold screen:
batch 5 and batch 6 review rounds 8-28.

Moved verbatim from test_medicaid_ltss_financial_invariants.py, which had grown
to over an hour in one file, longer than a CI shard can safely run.
"""

import gc

import numpy as np
import pytest

from policyengine_us import Simulation


_RELEASE_MEM_COUNTER = 0


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    global _RELEASE_MEM_COUNTER
    yield
    _RELEASE_MEM_COUNTER += 1
    if _RELEASE_MEM_COUNTER % 16 == 0:
        gc.collect()
    else:
        gc.collect(1)


PERIOD = "2026-07"
YEAR = "2026"


def _batch6_sim(situation=None, reform=None, **kwargs):
    """Build a Simulation for Batch 6 tests using PolicyEngine US's native
    isolated reform machinery (no custom test-only parameter proxy)."""
    return Simulation(situation=situation, reform=reform, **kwargs)


def test_batch5_reformed_csra_not_bypassed_by_exact_snapshot():
    """Guard Batch 5 Round-10 P2 #3: exact snapshot cents must not bypass a reformed CSRA formula."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH as PE_MONTH
    from policyengine_us.model_api import Person, Variable

    class FixedCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH

                def formula(person, period, parameters):
                    return 100_000.0

            self.update_variable(medicaid_ltss_csra)

    sim = Simulation(
        reform=FixedCsraReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 30_000_010
                    },
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_005},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "SD"}}},
        },
    )
    assert float(sim.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert not bool(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])


def test_batch6_round8_per_person_direct_csra_override_isolation():
    """Guard Batch 6 Round-8 & Round-9 P1: per-person isolation of direct
    medicaid_ltss_csra dollar overrides (including explicit $0 vs monthly None,
    both medicaid_ltss_csra_cents and exact snapshot cents, full-array
    set_input() overrides, and branch isolation after drop_computed_arrays())."""
    for h1_csra, h1_elig in [(100_000, True), (0, False)]:
        for h2_extra in (
            {
                "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                "medicaid_ltss_csra": {PERIOD: None},
            },
            {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                    PERIOD: 18_000_000
                },
                "medicaid_ltss_csra": {PERIOD: None},
            },
        ):
            sim = Simulation(
                situation={
                    "people": {
                        "h1_applicant": {
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_has_community_spouse": {PERIOD: True},
                            "medicaid_ltss_is_initial_eligibility_determination": {
                                PERIOD: True
                            },
                            "medicaid_ltss_csra": {PERIOD: h1_csra},
                            "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                            "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                            "medicaid_ltss_community_spouse_countable_resources": {
                                PERIOD: 90_000
                            },
                        },
                        "h2_cents_only": {
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_has_community_spouse": {PERIOD: True},
                            "medicaid_ltss_is_initial_eligibility_determination": {
                                PERIOD: True
                            },
                            "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                            "medicaid_ltss_community_spouse_countable_resources": {
                                PERIOD: 90_000
                            },
                            **h2_extra,
                        },
                    },
                    "marital_units": {
                        "m1": {"members": ["h1_applicant"]},
                        "m2": {"members": ["h2_cents_only"]},
                    },
                    "households": {
                        "h1": {"members": ["h1_applicant"], "state_code": {YEAR: "OK"}},
                        "h2": {
                            "members": ["h2_cents_only"],
                            "state_code": {YEAR: "OK"},
                        },
                    },
                }
            )
            assert list(
                sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]
            assert list(
                sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [h1_elig, True]

            # Child branch set_input([101_000, 0]) applies explicit $0 to h2 on child only.
            child = sim.get_branch("csra_override_child")
            child.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
            assert list(
                child.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [True, False]
            assert list(
                child.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [True, False]
            # Unmodified sibling child branch must remain isolated from parent set_input.
            sibling = sim.get_branch("csra_override_sibling")
            assert list(
                sibling.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]
            sim.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
            assert list(
                sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [True, False]
            assert list(
                sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [True, False]
            sibling.drop_computed_arrays()
            assert list(
                sibling.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]


def test_batch6_round10_regressions():
    """Guard Round-10 P1 findings: 1-point axis CSRA override isolation, root set_input preserving explicit eligibility inputs, and dataset-supplied [101_000, 0] precedence."""
    from policyengine_core.data import Dataset
    from policyengine_core.periods import period as pe_period
    from policyengine_us import Microsimulation

    # 1. One-point axis (count=1) preserves Household 2's exact-cent CSRA ([False, True]).
    for h2_key, h2_val in (
        ("medicaid_ltss_csra_cents", 9_000_000),
        (
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            18_000_000,
        ),
    ):
        sim_ax1 = Simulation(
            situation={
                "people": {
                    "h1_app": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_csra": {PERIOD: 0},
                        "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 90_000
                        },
                    },
                    "h2_app": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 90_000
                        },
                        h2_key: {PERIOD: h2_val},
                    },
                },
                "marital_units": {
                    "m1": {"members": ["h1_app"]},
                    "m2": {"members": ["h2_app"]},
                },
                "households": {
                    "h1": {"members": ["h1_app"], "state_code": {YEAR: "OK"}},
                    "h2": {"members": ["h2_app"], "state_code": {YEAR: "OK"}},
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_reported_gross_unearned_income",
                            "period": PERIOD,
                            "min": 1_000,
                            "max": 1_000,
                            "count": 1,
                        }
                    ]
                ],
            }
        )
        assert list(
            sim_ax1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [False, True]
        assert list(
            sim_ax1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
        ) == [False, True]

    # 2. Root set_input("medicaid_ltss_csra", ...) preserves caller-supplied eligibility inputs.
    sim_explicit_out = Simulation(
        situation={
            "people": {
                "h1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000
                    },
                },
                "h2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000
                    },
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["h1"]},
                "m2": {"members": ["h2"]},
            },
            "households": {
                "hh1": {"members": ["h1"], "state_code": {YEAR: "OK"}},
                "hh2": {"members": ["h2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    sim_explicit_out.set_input(
        "medicaid_ltss_csra_resource_eligible", PERIOD, [True, True]
    )
    sim_explicit_out.set_input(
        "is_medicaid_ltss_financial_threshold_eligible", PERIOD, [True, True]
    )
    sim_explicit_out.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
    assert list(
        sim_explicit_out.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    assert list(
        sim_explicit_out.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )
    ) == [True, True]
    assert (
        pe_period(PERIOD)
        in sim_explicit_out.get_holder(
            "medicaid_ltss_csra_resource_eligible"
        ).get_input_periods()
    )

    # 3. Dataset-supplied [101_000, 0] honors explicit $0 in both Simulation and Microsimulation.
    class LtssCsraDataset(Dataset):
        name = "ltss_csra_r10_test"
        label = "LTSS CSRA R10 dataset"
        file_path = "ltss_csra_r10_test.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            return self.load()

        def load(self):
            return {
                "person_id": {2026: np.array([1, 2])},
                "person_household_id": {2026: np.array([10, 20])},
                "person_marital_unit_id": {2026: np.array([100, 200])},
                "person_family_id": {2026: np.array([10, 20])},
                "person_tax_unit_id": {2026: np.array([10, 20])},
                "person_spm_unit_id": {2026: np.array([10, 20])},
                "household_id": {2026: np.array([10, 20])},
                "marital_unit_id": {2026: np.array([100, 200])},
                "family_id": {2026: np.array([10, 20])},
                "tax_unit_id": {2026: np.array([10, 20])},
                "spm_unit_id": {2026: np.array([10, 20])},
                "state_fips": {2026: np.array([40, 40])},
                "is_ssi_aged_blind_disabled": {2026: np.array([True, True])},
                "medicaid_ltss_setting": {
                    PERIOD: np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {PERIOD: np.array(["NONE", "NONE"])},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    PERIOD: np.array([1, 1])
                },
                "medicaid_ltss_has_community_spouse": {PERIOD: np.array([True, True])},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    PERIOD: np.array([True, True])
                },
                "medicaid_ltss_countable_resources": {
                    PERIOD: np.array([2_000.0, 2_000.0])
                },
                "medicaid_ltss_community_spouse_countable_resources": {
                    PERIOD: np.array([90_000.0, 90_000.0])
                },
                "medicaid_ltss_csra": {PERIOD: np.array([101_000.0, 0.0])},
                "medicaid_ltss_csra_cents": {PERIOD: np.array([9_000_000, 9_000_000])},
            }

    for sim_cls in (Simulation, Microsimulation):
        ds_sim = sim_cls(dataset=LtssCsraDataset())
        assert list(
            ds_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [True, False]
        assert list(
            ds_sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
        ) == [True, False]


def test_batch6_round11_regressions():
    """Guard Round-11 P1 findings: sparse CSRA ordinary snapshot preservation, explicit dataset -0.0, AR carry-forward & axis isolation, OK exact annual ceiling & exempt earned QIT deposit, OK/KY continuing minor separation, and KY non-community separation-month spouse."""
    from policyengine_core.data import Dataset
    from policyengine_us import Microsimulation

    # 1 (P1 #1): Sparse CSRA override on HH1 preserves HH2 ordinary $200k snapshot CSRA ($100k -> True).
    sim_sparse = Simulation(
        situation={
            "people": {
                "h1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000
                    },
                    "medicaid_ltss_csra": {PERIOD: 50_000},
                },
                "h2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 200_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["h1"]},
                "m2": {"members": ["h2"]},
            },
            "households": {
                "hh1": {"members": ["h1"], "state_code": {YEAR: "OK"}},
                "hh2": {"members": ["h2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    assert list(
        sim_sparse.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [True, True]

    # 2 (P1 #2): Dataset-supplied [101_000, -0.0] honors explicit -0.0 in both Simulation and Microsimulation.
    class LtssCsraNegZeroDataset(Dataset):
        name = "ltss_csra_r11_negzero_test"
        label = "LTSS CSRA R11 negzero dataset"
        file_path = "ltss_csra_r11_negzero_test.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            return self.load()

        def load(self):
            return {
                "person_id": {2026: np.array([1, 2])},
                "person_household_id": {2026: np.array([10, 20])},
                "person_marital_unit_id": {2026: np.array([100, 200])},
                "person_family_id": {2026: np.array([10, 20])},
                "person_tax_unit_id": {2026: np.array([10, 20])},
                "person_spm_unit_id": {2026: np.array([10, 20])},
                "household_id": {2026: np.array([10, 20])},
                "marital_unit_id": {2026: np.array([100, 200])},
                "family_id": {2026: np.array([10, 20])},
                "tax_unit_id": {2026: np.array([10, 20])},
                "spm_unit_id": {2026: np.array([10, 20])},
                "state_fips": {2026: np.array([40, 40])},
                "is_ssi_aged_blind_disabled": {2026: np.array([True, True])},
                "medicaid_ltss_setting": {
                    PERIOD: np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {PERIOD: np.array(["NONE", "NONE"])},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    PERIOD: np.array([1, 1])
                },
                "medicaid_ltss_has_community_spouse": {PERIOD: np.array([True, True])},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    PERIOD: np.array([True, True])
                },
                "medicaid_ltss_countable_resources": {
                    PERIOD: np.array([2_000.0, 2_000.0])
                },
                "medicaid_ltss_community_spouse_countable_resources": {
                    PERIOD: np.array([90_000.0, 90_000.0])
                },
                "medicaid_ltss_csra": {PERIOD: np.array([101_000.0, np.float32(-0.0)])},
                "medicaid_ltss_csra_cents": {PERIOD: np.array([9_000_000, 9_000_000])},
            }

    for sim_cls in (Simulation, Microsimulation):
        ds_sim = sim_cls(dataset=LtssCsraNegZeroDataset())
        assert list(
            ds_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [True, False]


def test_batch6_round13_set_input_cents_invalidation():
    """Guard non-YAML post-calculate Simulation.set_input invalidation on exact-cent overrides, sparse CSRA reforms, and varying timing axes."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    sit_cont_csra = {
        "people": {
            "hh1": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_csra": {PERIOD: 50_000},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 52_000},
                "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 50_000},
            },
            "hh2": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 200_000
                },
                "medicaid_ltss_individual_countable_resources": {PERIOD: 102_000},
                "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 100_000},
            },
        },
        "marital_units": {"m1": {"members": ["hh1"]}, "m2": {"members": ["hh2"]}},
        "households": {
            "h1": {"members": ["hh1"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["hh2"], "state_code": {YEAR: "OK"}},
        },
    }
    sim = Simulation(situation=sit_cont_csra)
    assert list(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]
    sim.set_input("medicaid_ltss_csra_cents", PERIOD, [-1, 0])
    assert list(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        False,
    ]

    # Round-14 P1 #1a: Clearing medicaid_ltss_csra_cents to -1 invalidates cached medicaid_ltss_csra and eligibility.
    sit_clear_csra = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 40_000
                },
                "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 90_000},
                "medicaid_ltss_csra_cents": {PERIOD: 10_000_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
    }
    sim_clear = Simulation(situation=sit_clear_csra)
    assert float(sim_clear.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert bool(
        sim_clear.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_clear.set_input("medicaid_ltss_csra_cents", PERIOD, [-1])
    assert float(sim_clear.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        32_534.22, abs=0.01
    )
    assert not bool(
        sim_clear.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # Round-14 P1 #1b: Updating medicaid_ltss_home_market_value_cents invalidates home-equity and composite eligibility.
    sit_he_cents = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                "medicaid_ltss_home_market_value_cents": {PERIOD: 75_200_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
    }
    sim_he = Simulation(situation=sit_he_cents)
    assert bool(sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert bool(
        sim_he.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_he.set_input("medicaid_ltss_home_market_value_cents", PERIOD, [75_200_001])
    assert not bool(sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert not bool(
        sim_he.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # Round-14 P1 #2: Sparse direct CSRA input with KY-only defined_for CSRA reform must not leak into SD applicant.
    class KyOnlyCsraReform(Reform):
        def apply(self):
            class is_ky_csra_resident(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "KY resident flag for CSRA reform"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.KY

            class medicaid_ltss_csra(Variable):
                defined_for = "is_ky_csra_resident"

                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 100_000.0, dtype=np.float32)

            if "is_ky_csra_resident" in self.variables:
                self.update_variable(is_ky_csra_resident)
            else:
                if self.get_variable(is_ky_csra_resident.__name__) is None:
                    self.add_variable(is_ky_csra_resident)
                else:
                    self.update_variable(is_ky_csra_resident)
            self.update_variable(medicaid_ltss_csra)

    sim_ref = _batch6_sim(
        reform=KyOnlyCsraReform,
        situation={
            "people": {
                "ky_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 50_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000
                    },
                },
                "sd_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["ky_p"]}, "m2": {"members": ["sd_p"]}},
            "households": {
                "h1": {"members": ["ky_p"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["sd_p"], "state_code": {YEAR: "SD"}},
            },
        },
    )
    assert list(sim_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        False,
    ]

    # Round-14 P1 #3: Two-point False/True timing axes preserve per-cell values across June->July carry-forward and same-month sparse flags.
    sim_2pt_june = Simulation(
        situation={
            "people": {
                "ok_minor": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                },
                "other_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "ok_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_minor"]},
                "m2": {"members": ["other_p"]},
            },
            "households": {
                "h1": {"members": ["ok_minor"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_p"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": "2026-06",
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_2pt_june.calculate(
            "medicaid_ltss_is_initial_eligibility_determination", PERIOD
        )
    )[0::2] == [False, True]
    assert list(
        sim_2pt_june.calculate(
            "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    )[0::2] == [False, True]

    sim_2pt_july = Simulation(
        situation={
            "people": {
                "ok_minor": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "other_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ok_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_minor"]},
                "m2": {"members": ["other_p"]},
            },
            "households": {
                "h1": {"members": ["ok_minor"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_p"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": PERIOD,
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_2pt_july.calculate(
            "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    )[0::2] == [False, True]

    # Round-15 P1 #1: Updating medicaid_ltss_countable_resources_cents clears Idaho's CP income & pathway cache.
    sit_id_cp = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: False},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                "medicaid_ltss_countable_resources": {PERIOD: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: False},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                "medicaid_ltss_countable_resources": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_id_cached = Simulation(situation=sit_id_cp)
    assert not bool(
        sim_id_cached.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )[0]
    )
    sim_id_cached.set_input(
        "medicaid_ltss_countable_resources_cents", PERIOD, [300_000, 0]
    )
    sit_id_fresh = {
        **sit_id_cp,
        "people": {
            "sp_a": {
                **sit_id_cp["people"]["sp_a"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 300_000},
            },
            "sp_b": {
                **sit_id_cp["people"]["sp_b"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 0},
            },
        },
    }
    sim_id_fresh = Simulation(situation=sit_id_fresh)
    for var_name in (
        "medicaid_ltss_individual_countable_income",
        "is_medicaid_ltss_income_eligible",
        "medicaid_ltss_csra_resource_eligible",
        "is_medicaid_ltss_financial_threshold_eligible",
    ):
        assert list(sim_id_cached.calculate(var_name, PERIOD)) == list(
            sim_id_fresh.calculate(var_name, PERIOD)
        )
    assert bool(
        sim_id_cached.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )[0]
    )

    # Round-16 P1 #1a: Year-wide cents write preserves explicit monthly income inputs.
    sit_yr_keep = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_individual_countable_income": {PERIOD: 999},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_individual_countable_income": {PERIOD: 998},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_yr_keep = Simulation(situation=sit_yr_keep)
    _ = sim_yr_keep.calculate("medicaid_ltss_individual_countable_income", YEAR)
    sim_yr_keep.set_input("medicaid_ltss_countable_resources_cents", YEAR, [300_000, 0])
    assert list(
        sim_yr_keep.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == [999.0, 998.0]

    # Round-16 P1 #1b: July-only cents write invalidates cached annual sum.
    sit_ann_inv = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_reported_gross_unearned_income": {YEAR: 3_100},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_reported_gross_unearned_income": {YEAR: 0},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_ann_cached = Simulation(situation=sit_ann_inv)
    _ = sim_ann_cached.calculate("medicaid_ltss_individual_countable_income", YEAR)
    sim_ann_cached.set_input(
        "medicaid_ltss_countable_resources_cents", PERIOD, [300_000, 0]
    )
    sit_ann_fresh = {
        **sit_ann_inv,
        "people": {
            "sp_a": {
                **sit_ann_inv["people"]["sp_a"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 300_000},
            },
            "sp_b": {
                **sit_ann_inv["people"]["sp_b"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 0},
            },
        },
    }
    sim_ann_fresh = Simulation(situation=sit_ann_fresh)
    assert list(
        sim_ann_cached.calculate("medicaid_ltss_individual_countable_income", YEAR)
    ) == list(
        sim_ann_fresh.calculate("medicaid_ltss_individual_countable_income", YEAR)
    )

    # Round-16 P1 #2: Oklahoma trust validator honors reformed ssi_unearned_income.
    class OkHalfPensionReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                def formula(person, period, parameters):
                    return person("taxable_private_pension_income", period) * 0.5

            self.update_variable(ssi_unearned_income)

    sim_ok_ref = _batch6_sim(
        reform=OkHalfPensionReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 96_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert not bool(
        sim_ok_ref.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    assert bool(sim_ok_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Round-16 P1 #3: Under a Kentucky-only CSRA reform, SD csra_cents does not diverge from reformed $0 CSRA.
    class KyOnlyCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period, parameters):
                    state = person.household("state_code", period)
                    return np.where(state == state.possible_values.KY, 100_000.0, 0.0)

            self.update_variable(medicaid_ltss_csra)

    sim_sd_ref = _batch6_sim(
        reform=KyOnlyCsraReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "SD"}}},
        },
    )
    assert float(sim_sd_ref.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert not bool(
        sim_sd_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # 8 (R17 P1 #1): Fast-cache eviction on July cents update (cache opt-out / _fast_cache).
    sim_fc = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_001},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    sim_fc.opt_out_cache = True
    orig_bl = sim_fc.tax_benefit_system.cache_blacklist
    sim_fc.tax_benefit_system.cache_blacklist = {"medicaid_ltss_csra_resource_eligible"}
    try:
        assert not bool(
            sim_fc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )
        sim_fc.set_input(
            "medicaid_ltss_countable_resources_cents", PERIOD, np.array([15_200_000])
        )
        assert bool(sim_fc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    finally:
        sim_fc.tax_benefit_system.cache_blacklist = orig_bl

    # 9 (R17 P1 #2): OK trust accepts full $4,000 deposit when gross_unearned_income is reformed directly.
    class OkDirectGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 4_000.0)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ok_g = _batch6_sim(
        reform=OkDirectGrossReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 96_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert bool(sim_ok_g.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 10 (R17 P1 #3): Metadata-only CSRA default_value reform preserves exact-cent precision.
    class CsraMetaReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                default_value = 1.0

            self.update_variable(medicaid_ltss_csra)

    sim_meta = _batch6_sim(
        reform=CsraMetaReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                    "medicaid_ltss_csra_cents": {PERIOD: 15_000_002},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert bool(sim_meta.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 11 (R17 P1 #4): Sparse CSRA inputs with two-argument CSRA reform do not raise TypeError.
    class TwoArgCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period):
                    return np.full(person.count, 50_000.0)

            self.update_variable(medicaid_ltss_csra)

    sim_2arg = _batch6_sim(
        reform=TwoArgCsraReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                },
                "p2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim_2arg.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]


def test_batch6_round18_regressions():
    """Verify all 8 Batch 6 Round-18 P1 fixes."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    # 1 (P1 #1): OK separation timing update invalidates cached pathway.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    sim1.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, np.array([True])
    )
    sim1.set_input(
        "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD, np.array([True])
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )

    # 2 (P1 #2): Setting July home value to $800,000 invalidates cached August eligibility.
    sim2 = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-06": 700_000},
                    "medicaid_ltss_home_ownership_share": {"2026-06": 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(sim2.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    sim2.set_input("medicaid_ltss_home_market_value", "2026-07", np.array([800_000.0]))
    assert not bool(sim2.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])

    # 3 (P1 #3): Metadata-only default_value reform on gross_unearned does not approve OK trust at strict ceiling.
    class OkDefaultOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                default_value = 1.0

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim3 = _batch6_sim(
        reform=OkDefaultOnlyReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 12_000.01},
                    "taxable_private_pension_income": {YEAR: 79_643.99},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 1_000.01},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 6_637.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert not bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P1 #4): Sparse CSRA handles keyword-only params in formula(person, period, *, amount=50_000.0).
    class KwOnlyCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, *, amount=50_000.0):
                    return np.full(person.count, amount)

            self.update_variable(medicaid_ltss_csra)

    sim4 = _batch6_sim(
        reform=KwOnlyCsraReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 82_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 5 (P1 #5): Sparse CSRA handles adds-only replacement.
    class AddsCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                adds = [
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
                ]
                formula = None

            self.update_variable(medicaid_ltss_csra)

    sim5 = _batch6_sim(
        reform=AddsCsraReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 50_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 82_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 6 (P1 #6): CSRA defined_for reform preserves exact cents when applicant satisfies mask.
    class DefinedForCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                defined_for = "medicaid_ltss_has_community_spouse"

            self.update_variable(medicaid_ltss_csra)

    sim6 = _batch6_sim(
        reform=DefinedForCsraReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                    "medicaid_ltss_csra_cents": {PERIOD: 15_000_002},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert bool(sim6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 7 (P1 #7): Sparse KY timing input does not override active reform for unrelated minor.
    class KySepFalseReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim7 = _batch6_sim(
        reform=KySepFalseReform,
        situation={
            "people": {
                "minor": {
                    "age": {YEAR: 16},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "adult": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["adult"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["adult"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert (
        sim7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 8 (P1 #8): AR honors formula-derived qualifying LTCI reimbursements.
    class ArLtciFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim8 = _batch6_sim(
        reform=ArLtciFormulaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert (
        float(sim8.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert bool(sim8.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round19_regressions():
    """Verify all 6 Batch 6 Round-19 P1 fixes."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, MaritalUnit, MONTH, USD

    # 1 (P1 #1): Post-build updates on KY ICF/IID, OK initial flag, & pre-2006 grandfathering invalidate cached LTSS eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert not bool(sim1.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim1.set_input("ky_medicaid_ltss_is_icf_iid", PERIOD, np.array([True]))
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    sim1.set_input(
        "medicaid_ltss_grandfathered_pre_2006_home_equity", PERIOD, np.array([True])
    )
    assert bool(sim1.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # 2 (P1 #2): Exact CSRA snapshot respects false defined_for mask on medicaid_ltss_csra.
    class CsraDefinedForFalseReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                defined_for = "is_blind"

            self.update_variable(medicaid_ltss_csra)

    sim2 = _batch6_sim(
        reform=CsraDefinedForFalseReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 10_000_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 50_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert float(sim2.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert not bool(sim2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 3 (P1 #3): Sparse CSRA fallback handles cross-entity MaritalUnit adds reform without ValueError.
    class CsraMaritalUnitAddsReform(Reform):
        def apply(self):
            class custom_mu_csra_addon(Variable):
                value_type = float
                entity = MaritalUnit
                definition_period = MONTH
                unit = USD
                label = "Custom MU CSRA addon"

                def formula(marital_unit, period, parameters):
                    return np.full(marital_unit.count, 50_000.0)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["custom_mu_csra_addon"]

            if "custom_mu_csra_addon" not in self.variables:
                self.add_variable(custom_mu_csra_addon)
            self.replace_variable(medicaid_ltss_csra)

    sim3 = _batch6_sim(
        reform=CsraMaritalUnitAddsReform,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 40_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 42_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim3.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 4 (P1 #4): Sparse KY timing input respects defined_for mask on omitted row.
    class KyTimingDefinedForReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim4 = _batch6_sim(
        reform=KyTimingDefinedForReform,
        situation={
            "people": {
                "minor": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["other"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert (
        sim4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 5 (P1 #5): Sparse AR LTCI input on another applicant does NOT suppress formula-derived LTCI reimbursement.
    class ArLtciSparseFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim5 = _batch6_sim(
        reform=ArLtciSparseFormulaReform,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert (
        float(sim5.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert list(sim5.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        False,
    ]

    # 6 (P1 #6): OK trust validator honors effective special_income_limit on a reformed branch ($2,500 limit, $2,750 full deposit -> valid).
    sim6 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    br6 = sim6.get_branch("low_sil")
    br6.set_input("medicaid_ltss_special_income_limit", PERIOD, np.array([2_500.0]))
    assert bool(br6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round20_regressions():
    """Verify all 5 Batch 6 Round-20 P1 fixes (OK deposit update cache invalidation, mixed DE+OK order independence with reformed SIL, KY adds/defined_for sparse timing, AR abolished LTCI fallback, and KY float32 sparse CSRA sum parity)."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import (
        Variable,
        Person,
        MaritalUnit,
        Household,
        MONTH,
        USD,
    )

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): Updating OK QIT deposit via set_input invalidates cached trust & eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        sim1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim1.set_input(
        "medicaid_ltss_unearned_income_deposited_to_qit", PERIOD, np.array([3_499.0])
    )
    assert not bool(
        sim1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 2 (P1 #2): Mixed DE+OK with reformed $2,500 SIL is calculation-order-independent.
    class _LowSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0)

            self.update_variable(medicaid_ltss_special_income_limit)

    mixed_sit = {
        "people": {
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750},
            },
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
            },
        },
        "marital_units": {"m1": {"members": ["ok_p"]}, "m2": {"members": ["de_p"]}},
        "households": {
            "h1": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
        },
    }
    sim2a = _batch6_sim(reform=_LowSilReform, situation=mixed_sit)
    assert bool(
        sim2a.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim2b = _batch6_sim(reform=_LowSilReform, situation=mixed_sit)
    sim2b.calculate("medicaid_ltss_special_income_limit", PERIOD)
    assert bool(
        sim2b.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 3 (P1 #3): Sparse KY timing respects formula-free adds=['is_blind'] AND defined_for on direct calc.
    class _KyAddsReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY minor sep adds"
                default_value = False
                adds = ["is_blind"]

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    ky_sparse_sit = {
        "people": {
            "minor": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "other": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {PERIOD: False},
            },
        },
        "marital_units": {
            "m1": {"members": ["minor"]},
            "m2": {"members": ["other"]},
        },
        "households": {
            "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["other"], "state_code": {YEAR: "KY"}},
        },
    }
    sim3a = _batch6_sim(reform=_KyAddsReform, situation=ky_sparse_sit)
    assert (
        sim3a.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    class _KyDefForReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim3b = _batch6_sim(reform=_KyDefForReform, situation=ky_sparse_sit)
    assert not bool(
        sim3b.calculate("ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD)[
            0
        ]
    )

    # 4 (P1 #4): Sparse AR LTCI fallback does NOT restore an abolished formula.
    class _ArLtciAbolishedReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)
            abol_p = Parameter(
                "gov.abolitions.medicaid_ltss_long_term_care_insurance_income",
                data={"values": {"2026-01-01": True}},
            )
            if (
                "medicaid_ltss_long_term_care_insurance_income"
                not in self.parameters.gov.abolitions.children
            ):
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_long_term_care_insurance_income", abol_p
                )

    sim4 = _batch6_sim(
        reform=_ArLtciAbolishedReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert not bool(sim4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5 (P1 #5): Sparse CSRA adds matches Core's float32 sum ($150,000.015625 -> fail at $152,000.02).
    class _KyCsraAddsReform(Reform):
        def apply(self):
            class ky_mu_comp(Variable):
                value_type = float
                entity = MaritalUnit
                definition_period = MONTH
                unit = USD
                label = "KY MU CSRA component"
                default_value = 100_000.01

            class ky_hh_comp(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "KY HH CSRA component"
                default_value = 50_000.01

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["ky_mu_comp", "ky_hh_comp"]

            if "ky_mu_comp" not in self.variables:
                self.add_variable(ky_mu_comp)
            if "ky_hh_comp" not in self.variables:
                self.add_variable(ky_hh_comp)
            self.replace_variable(medicaid_ltss_csra)

    sim5_base = _batch6_sim(
        reform=_KyCsraAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        },
    )
    sim5_sparse = _batch6_sim(
        reform=_KyCsraAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_csra": {PERIOD: 100_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert bool(
        sim5_base.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    ) == bool(sim5_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert not bool(
        sim5_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch6_round21_regressions():
    """Guard all 6 P1 findings + 1 P2 finding from Batch 6 Round-21 review."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, USD, Household, Person, Variable

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): Raising OK reported_gross_unearned_income via set_input invalidates
    # computed gross_unearned_income and updates trust/income eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim1.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [3_501.0])
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #2): Mixed DE+OK with a $2,500 SIL reform reading assistance_unit_size
    # works identically regardless of whether eligibility or SIL is calculated first.
    class _DeOkSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                def formula(person, period, parameters):
                    unit = person("medicaid_ltss_assistance_unit_size", period)
                    return np.where(unit >= 1, 2_500.0, 2_500.0)

            self.update_variable(medicaid_ltss_special_income_limit)

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750.0},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    sim2_elig_first = _batch6_sim(reform=_DeOkSilReform, situation=de_ok_sit)
    assert bool(
        sim2_elig_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )
    sim2_sil_first = _batch6_sim(reform=_DeOkSilReform, situation=de_ok_sit)
    assert float(
        sim2_sil_first.calculate("medicaid_ltss_special_income_limit", PERIOD)[1]
    ) == pytest.approx(2_500.0)
    assert bool(sim2_sil_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # 3 (P1 #3): KY direct timing flag under defined_for="is_blind" matches
    # single-household behavior both with sparse other households and post-construction apply_reform.
    class _KyDefinedForBlindReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    def _ky_minor_sit(blind, with_other_hh=False):
        people = {
            "a": {
                "age": {YEAR: 10},
                "is_blind": {YEAR: blind},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}}
        if with_other_hh:
            people["b"] = {
                "age": {YEAR: 10},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {PERIOD: False},
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {"members": ["b"], "state_code": {YEAR: "KY"}}
        return {"people": people, "marital_units": mus, "households": hhs}

    sim3_single = _batch6_sim(
        reform=_KyDefinedForBlindReform, situation=_ky_minor_sit(True, False)
    )
    sim3_sparse = _batch6_sim(
        reform=_KyDefinedForBlindReform, situation=_ky_minor_sit(True, True)
    )
    assert (
        bool(
            sim3_single.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is True
    )
    assert (
        bool(
            sim3_sparse.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is True
    )
    sim3_post = Simulation(situation=_ky_minor_sit(False, True))
    sim3_post.apply_reform(_KyDefinedForBlindReform)
    assert (
        bool(
            sim3_post.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is False
    )

    # 4 (P1 #4): KY sparse timing flag preserves inherited-formula precedence over
    # adds AND casts negative subtracts totals via != 0 (True), matching Core.
    class _KyAddsInheritedReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                adds = ["is_blind"]

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    class _KySubtractsNegativeReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY minor sep negative subtracts"
                default_value = False
                subtracts = ["monthly_age"]

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    for ref_cls in (_KyAddsInheritedReform, _KySubtractsNegativeReform):
        s_one = _batch6_sim(reform=ref_cls, situation=_ky_minor_sit(False, False))
        s_two = _batch6_sim(reform=ref_cls, situation=_ky_minor_sit(False, True))
        assert (
            s_one.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
                0
            ]
            == s_two.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
            == "UNMODELED"
        )

    # 5 (P1 #5): AR LTCI sparse adds/subtracts matches Core's sequential float32 arithmetic.
    class _ArLtciSeqReform(Reform):
        def apply(self):
            for name, val in (
                ("ar_c1", 520.12),
                ("ar_c2", 778.29),
                ("ar_c3", 139.43),
                ("ar_c4", 919.84),
            ):
                cls = type(
                    name,
                    (Variable,),
                    {
                        "value_type": float,
                        "entity": Person,
                        "definition_period": MONTH,
                        "unit": USD,
                        "label": name,
                        "default_value": val,
                    },
                )
                if name not in self.variables:
                    self.add_variable(cls)

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AR LTCI seq"
                adds = ["ar_c1", "ar_c2", "ar_c3"]
                subtracts = ["ar_c4"]

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    def _ar_sit(with_sparse):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}}
        if with_sparse:
            people["b"] = {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {"members": ["b"], "state_code": {YEAR: "AR"}}
        return {"people": people, "marital_units": mus, "households": hhs}

    sim5a = _batch6_sim(reform=_ArLtciSeqReform, situation=_ar_sit(False))
    sim5b = _batch6_sim(reform=_ArLtciSeqReform, situation=_ar_sit(True))
    assert float(
        sim5a.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == float(sim5b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
    assert bool(sim5a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) == bool(
        sim5b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 6 (P1 #6): Sparse CSRA single component ($100,000.01) & sequential subtraction
    # ($150,000.03 - $0.01 - $0.01) match Core identically with and without sparse override.
    class _CsraSingleCompReform(Reform):
        def apply(self):
            class csra_s1(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "CSRA single"
                default_value = 100_000.01

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["csra_s1"]

            if "csra_s1" not in self.variables:
                self.add_variable(csra_s1)
            self.replace_variable(medicaid_ltss_csra)

    class _CsraSeqSubReform(Reform):
        def apply(self):
            for name, val in (
                ("csra_b1", 150_000.03),
                ("csra_d1", 0.01),
                ("csra_d2", 0.01),
            ):
                cls = type(
                    name,
                    (Variable,),
                    {
                        "value_type": float,
                        "entity": Person,
                        "definition_period": MONTH,
                        "unit": USD,
                        "label": name,
                        "default_value": val,
                    },
                )
                if name not in self.variables:
                    self.add_variable(cls)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["csra_b1"]
                subtracts = ["csra_d1", "csra_d2"]

            self.replace_variable(medicaid_ltss_csra)

    for ref_cls, res_cents, expected in (
        (_CsraSingleCompReform, 10_200_001, True),
        (_CsraSeqSubReform, 15_200_001, False),
    ):
        base_s = {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: res_cents},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
        sparse_s = {
            "people": {
                **base_s["people"],
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
        r_base = bool(
            _batch6_sim(reform=ref_cls, situation=base_s).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        r_sparse = bool(
            _batch6_sim(reform=ref_cls, situation=sparse_s).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        assert r_base == r_sparse == expected


def test_batch6_round22_regressions():
    """Verify all 6 Batch 6 Round-22 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P1 #1): Mixed DE+OK with direct DE qit_adjusted_earned_income avoids CycleError under baseline & $2,500 SIL reform.
    class _Sil2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 SIL"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_special_income_limit)

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_qit_adjusted_earned_income": {PERIOD: 500},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    for ref in (None, _Sil2500Reform):
        s_do = _batch6_sim(reform=ref, situation=de_ok_sit)
        assert list(s_do.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
            1,
            1,
        ]

    # 2 (P1 #2): TX couple at exact $5,964 via annual income + QIT keeps [2, 2] with unrelated OK household.
    tx_base = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "taxable_private_pension_income": {YEAR: 500_000},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 37_036},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "taxable_private_pension_income": {YEAR: 16_000},
        },
    }
    s_tx_ok = Simulation(
        situation={
            "people": {
                **tx_base,
                "c": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
            },
            "marital_units": {
                "m_tx": {"members": ["a", "b"]},
                "m_ok": {"members": ["c"]},
            },
            "households": {
                "h_tx": {"members": ["a", "b"], "state_code": {YEAR: "TX"}},
                "h_ok": {"members": ["c"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        s_tx_ok.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_ok.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [True, True]

    # 3 (P1 #3): Sparse KY timing preserves Core carry-over (June True -> July True) under formula-free reform.
    class _KyFormulaFreeReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY formula-free minor sep"
                default_value = False

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    s_ky_co = _batch6_sim(
        reform=_KyFormulaFreeReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(
        s_ky_co.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 4 (P1 #4): set_input(is_initial_eligibility_determination=False) invalidates cached KY minor separation flag.
    s_ky_inv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        s_ky_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    s_ky_inv.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [False]
    )
    assert (
        s_ky_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 5 (P1 #5): Unrelated same-month LTCI input does not activate a reformed $1,000 formula-free default for omitted AR applicant.
    class _ArLtciDefault1000Reform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AR LTCI default 1000"
                default_value = 1_000.0

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    s_ar_def = _batch6_sim(
        reform=_ArLtciDefault1000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert not bool(s_ar_def.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 6 (P1 #6): Sparse KY CSRA default $150,000.02 with all-false defined_for uses Core's float32 cast (matching alone=False).
    class _KyCsraDefCastReform(Reform):
        def apply(self):
            class ky_always_false(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Always false"
                default_value = False

            if "ky_always_false" not in self.variables:
                self.add_variable(ky_always_false)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "KY CSRA default 150000.02"
                default_value = 150_000.02
                defined_for = "ky_always_false"

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_csra)

    ky_csra_alone = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
    }
    ky_csra_sparse = {
        "people": {
            **ky_csra_alone["people"],
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_csra": {PERIOD: 50_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    assert (
        bool(
            _batch6_sim(reform=_KyCsraDefCastReform, situation=ky_csra_alone).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        == bool(
            _batch6_sim(
                reform=_KyCsraDefCastReform, situation=ky_csra_sparse
            ).calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )
        is False
    )


def test_batch6_round23_regressions():
    """Verify all 8 Batch 6 Round-23 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P1 #1): Default-only QIT reform preserves active formula without CycleError in DE+OK.
    class _DefaultOnlyQitEarnedReform(Reform):
        def apply(self):
            self.variables[
                "medicaid_ltss_qit_adjusted_earned_income"
            ].default_value = 1.0

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    assert list(
        _batch6_sim(reform=_DefaultOnlyQitEarnedReform, situation=de_ok_sit).calculate(
            "medicaid_ltss_assistance_unit_size", PERIOD
        )
    ) == [1, 1]

    # 2 (P1 #2): Direct DE qit_adjusted_unearned_income preserves needs-based QIT deposit cap with OK present.
    de_couple = {
        "s1": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_800},
            "medicaid_ltss_needs_based_income": {PERIOD: 3_780},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 60},
            "medicaid_ltss_needs_based_income_deposited_to_qit": {PERIOD: 60},
            "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_740},
        },
        "s2": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
        },
    }
    de_m1 = {
        "members": ["s1", "s2"],
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
            PERIOD: True
        },
        "medicaid_ltss_spouses_months_in_same_institutional_facility": {PERIOD: 6},
    }
    de_alone = {
        "people": de_couple,
        "marital_units": {"m1": de_m1},
        "households": {"h1": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}},
    }
    de_with_ok = {
        "people": {**de_couple, "ok_p": de_ok_sit["people"]["ok_p"]},
        "marital_units": {
            "m1": de_m1,
            "m2": {"members": ["ok_p"]},
        },
        "households": {
            "h1": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    s_de_a = Simulation(situation=de_alone)
    s_de_b = Simulation(situation=de_with_ok)
    assert list(s_de_a.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        2,
        2,
    ]
    assert list(s_de_b.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(s_de_a.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert list(s_de_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        True,
        True,
    ]

    # 3 (P1 #3): TX investment-interest arithmetic matches between unit selection and eligibility both alone and with OK.
    tx_int_people = {
        "t1": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 42_000.02},
            "medicaid_ltss_interest_income": {PERIOD: 40_000.02},
            "tx_medicaid_ltss_countable_interest_and_dividends": {PERIOD: 39_000.0},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 35_036.0},
        },
        "t2": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
        },
    }
    s_tx_int_alone = Simulation(
        situation={
            "people": tx_int_people,
            "marital_units": {"m1": {"members": ["t1", "t2"]}},
            "households": {"h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}}},
        }
    )
    s_tx_int_ok = Simulation(
        situation={
            "people": {**tx_int_people, "ok_p": de_ok_sit["people"]["ok_p"]},
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        s_tx_int_alone.calculate("medicaid_ltss_assistance_unit_size", PERIOD)
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_int_ok.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_int_alone.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    assert list(
        s_tx_int_ok.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]
    ) == [
        True,
        True,
    ]

    # 4 (P1 #4): TX gross unearned income update invalidates cached couple countable income.
    tx_upd = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_000.0},
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
                },
                "ok_p": de_ok_sit["people"]["ok_p"],
            },
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(tx_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        False,
        True,
    ]
    tx_upd.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [5_900.0, 0.0, 3_500.0]
    )
    assert list(tx_upd.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(tx_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        True,
        True,
    ]

    # 5 (P1 #5): KY formula-free timing preserves June carry-over into August after July mixed batch.
    class _KyFormulaFreeSepReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Formula-free KY minor sep"
                default_value = False

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    ky_aug_sit = {
        "people": {
            "a": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                    "2026-06": True
                },
            },
            "b": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                    "2026-07": False
                },
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    s_ky_aug = _batch6_sim(reform=_KyFormulaFreeSepReform, situation=ky_aug_sit)
    assert list(
        s_ky_aug.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert list(
        s_ky_aug.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 6 (P1 #6): Updating June initial_eligibility_determination propagates to July in sparse batch.
    ky_jun_upd = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-06": False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        ky_jun_upd.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    ky_jun_upd.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-06", [True, True]
    )
    assert list(
        ky_jun_upd.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 7 (P1 #7): AR annual LTCI is isolated from unrelated monthly LTCI & set_input=None annual default.
    ar_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert (
        float(ar_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert bool(ar_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True

    class _LtciNoSetInputReform(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.default_value = 1_000.0
            v.set_input = None

    ar_no_si = _batch6_sim(
        reform=_LtciNoSetInputReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert (
        float(
            ar_no_si.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        )
        == 3_500.0
    )
    assert (
        bool(ar_no_si.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )

    # 8 (P1 #8): Sparse KY CSRA input preserves prior June explicit allowance under formula-free reform.
    class _FormulaFreeCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free CSRA"
                default_value = 0.0

            self.replace_variable(medicaid_ltss_csra)

    ky_csra_ff_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_countable_resources": {
                    "2026-06": 40_000.0,
                    "2026-07": 40_000.0,
                    "2026-08": 40_000.0,
                },
                "medicaid_ltss_csra": {"2026-06": 50_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_csra": {"2026-07": 10_000.0},
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    s_ky_csra_ff = _batch6_sim(reform=_FormulaFreeCsraReform, situation=ky_csra_ff_sit)
    assert (
        bool(
            s_ky_csra_ff.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
        )
        is True
    )
    assert (
        bool(
            s_ky_csra_ff.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
        )
        is True
    )


def test_batch6_round24_regressions():
    """Verify both Batch 6 Round-24 P1 fixes (P1-A dynamic LTSS invalidation & P1-B Microsimulation parity)."""
    import pandas as pd
    from policyengine_us.data import USSingleYearDataset
    from policyengine_us.system import Microsimulation

    # P1-A (1): Updating medicaid_ltss_reported_interest_income invalidates cached medicaid_ltss_interest_income.
    tx_int_upd = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 42_000.02},
                    "tx_medicaid_ltss_countable_interest_and_dividends": {
                        PERIOD: 39_000.0
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 35_036.0
                    },
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
                },
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        tx_int_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(
            bool
        )
    ) == [False, True]
    tx_int_upd.set_input(
        "medicaid_ltss_reported_interest_income", PERIOD, [40_000.02, 0.0, 0.0]
    )
    assert list(
        tx_int_upd.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [2, 2]
    assert list(
        tx_int_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(
            bool
        )
    ) == [True, True]

    # P1-A (2): Updating annual interest_income / taxable_interest_income invalidates
    # cached medicaid_ltss_interest_income & tx_medicaid_ltss_excluded_interest_and_dividends.
    tx_ann_int = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "pension_income": {YEAR: 24_000.0},
                    "tx_medicaid_ltss_countable_interest_and_dividends": {
                        PERIOD: 39_001.0
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 35_036.0
                    },
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                },
            },
            "marital_units": {"m1": {"members": ["t1", "t2"]}},
            "households": {"h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0] == 0.0
    tx_ann_int.set_input("taxable_interest_income", YEAR, [480_012.0, 0.0])
    assert np.isclose(
        tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0], 40_001.0
    )
    assert np.isclose(
        tx_ann_int.calculate(
            "tx_medicaid_ltss_excluded_interest_and_dividends", PERIOD
        )[0],
        1_000.0,
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]
    tx_ann_int.set_input("interest_income", YEAR, [468_000.0, 0.0])
    assert np.isclose(
        tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0], 39_000.0
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1-B: Microsimulation.set_input shares invalidation & explicit-marker updates with Simulation.
    # Person 0 & 1: TX couple (household 0, marital_unit 0); Person 2: KY minor (household 1, marital_unit 1).
    ds = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [0, 1, 2],
                "person_household_id": [0, 0, 1],
                "person_tax_unit_id": [0, 0, 1],
                "person_spm_unit_id": [0, 0, 1],
                "person_family_id": [0, 0, 1],
                "person_marital_unit_id": [0, 0, 1],
                "age": [75.0, 75.0, 15.0],
                "is_ssi_aged_blind_disabled": [True, True, True],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [0, 1],
                "state_fips": [48, 21],  # TX=48, KY=21
                "household_weight": [1.0, 1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [0, 1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [0, 1]}),
        family=pd.DataFrame({"family_id": [0, 1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [0, 1]}),
        time_period=2026,
    )
    msim = Microsimulation(dataset=ds)
    msim.set_input(
        "medicaid_ltss_setting",
        "2026-06",
        ["INSTITUTIONAL", "INSTITUTIONAL", "INSTITUTIONAL"],
    )
    msim.set_input("medicaid_ltss_waiver", "2026-06", ["NONE", "NONE", "NONE"])
    msim.set_input(
        "medicaid_ltss_non_delaware_assistance_unit_size", "2026-06", [2, 2, 1]
    )
    msim.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        [6_000.0, 0.0, 500.0],
    )
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-06",
        [False, False, False],
    )
    # Warm TX couple income cache (fails at $6,000) & KY minor pathway (SPECIAL_INCOME at False).
    assert list(
        msim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [False, True]
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "SPECIAL_INCOME"
    )
    # Update TX income -> invalidates couple_countable_income & passes both spouses!
    msim.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        [5_900.0, 0.0, 500.0],
    )
    assert list(msim.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(
        msim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [True, True]
    # P2 #1: Explicitly test that Microsimulation.set_input writes the initial-determination
    # marker on June so July's mixed sparse batch (where person 0 has explicit July False
    # while person 2 omits July) resolves person 2 from June's explicit write!
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        PERIOD,
        [False, False, False],
    )
    msim.get_holder("medicaid_ltss_initial_determination_explicit_marker").set_input(
        PERIOD, np.array([True, False, False], dtype=bool)
    )
    msim.get_holder("medicaid_ltss_initial_determination_explicit_marker").set_input(
        "2026-06", np.array([False, False, False], dtype=bool)
    )
    # Before June is explicitly set, person 2 has no explicit timing flag -> defaults to True (UNMODELED).
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "UNMODELED"
    )
    # Setting June initial determination to False via Microsimulation.set_input writes the June
    # explicit marker AND invalidates cached July KY pathway so person 2 resolves to SPECIAL_INCOME!
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-06",
        [False, False, False],
    )
    assert bool(
        msim.get_holder(
            "medicaid_ltss_initial_determination_explicit_marker"
        ).get_array("2026-06")[2]
    )
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "SPECIAL_INCOME"
    )


def test_batch6_round25_regressions():
    """Verify all 4 Batch 6 Round-25 P1 fixes (_fast_cache-only trigger, upstream ordinary_dividend_income & monthly_age invalidation, mixed DE/OK QIT defined_for CycleError fix, and sparse KY timing flag cache warming)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1 / R26 P2 #1: Genuinely _fast_cache-only LTSS results (zero LTSS holder
    # inputs and holder storage disabled via _do_not_store=True) are invalidated when
    # annual interest_income is updated.
    sim_fc = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TX"}}},
        }
    )
    for v_name in list(sim_fc.tax_benefit_system.variables):
        if "medicaid_ltss" in v_name:
            h_fc = sim_fc.get_holder(v_name)
            if h_fc is not None:
                h_fc._do_not_store = True
    assert float(sim_fc.calculate("medicaid_ltss_interest_income", PERIOD)[0]) == 0.0
    # Confirm holder storage has zero known periods for medicaid_ltss_interest_income while _fast_cache holds it!
    assert (
        len(
            sim_fc.get_holder("medicaid_ltss_interest_income").get_known_periods(
                branch_name="default"
            )
        )
        == 0
    )
    assert any(
        isinstance(k, tuple) and k[0] == "medicaid_ltss_interest_income"
        for k in getattr(sim_fc, "_fast_cache", {})
    )
    sim_fc.set_input("interest_income", YEAR, [1_200.0])
    assert np.isclose(
        float(sim_fc.calculate("medicaid_ltss_interest_income", PERIOD)[0]), 100.0
    )

    # P1 #2a: Updating qualified_dividend_income invalidates ordinary_dividend_income & medicaid_ltss_dividend_income.
    sim_div = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert float(sim_div.calculate("medicaid_ltss_dividend_income", PERIOD)[0]) == 0.0
    sim_div.set_input("qualified_dividend_income", YEAR, [1_200.0])
    assert np.isclose(
        float(sim_div.calculate("medicaid_ltss_dividend_income", PERIOD)[0]), 100.0
    )

    # P1 #2b: Updating KY age from 17 to 18 invalidates monthly_age and makes the screen eligible.
    sim_ky_age = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 17},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert not bool(
        sim_ky_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_ky_age.set_input("age", YEAR, [18.0])
    assert float(sim_ky_age.calculate("monthly_age", PERIOD)[0]) == 18.0
    assert bool(
        sim_ky_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #3: QIT reform with defined_for in mixed DE/OK simulation does NOT raise CycleError.
    class _DefinedForQitReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_earned_income(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_qit_adjusted_earned_income)

    sim_cyc = _batch6_sim(
        reform=_DefinedForQitReform,
        situation={
            "people": {
                "de_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "de_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {
                    "members": ["de_a", "de_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 7
                    },
                },
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["de_a", "de_b"], "state_code": {YEAR: "DE"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_cyc.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True]

    # P1 #4: Warming a sparse KY timing flag caches the resolved [True, False] and keeps UNMODELED.
    class _NoFormulaKySep(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_institutional_separation(Variable):
                formula = None

            self.update_variable(ky_medicaid_ltss_is_month_of_institutional_separation)

    sim_warm = _batch6_sim(
        reform=_NoFormulaKySep,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert list(
        sim_warm.calculate(
            "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
        ).astype(bool)
    ) == [True, False]
    assert list(
        sim_warm.calculate(
            "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
        ).astype(bool)
    ) == [True, False]
    assert (
        sim_warm.calculate(
            "medicaid_ltss_financial_pathway", "2026-08"
        ).decode_to_str()[0]
        == "UNMODELED"
    )


def test_batch6_round26_regressions():
    """Verify all 4 Batch 6 Round-26 P1 fixes (DE/OK trust-first & qit-first no CycleError, order-independent OK $2,500 SIL reform, KY age/unemployment/state_fips invalidation, and read-only sparse timing resolution)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Requesting OK trust validity or QIT-adjusted earned income FIRST in a mixed DE/OK
    # simulation with a defined_for QIT reform does NOT raise CycleError (tracing on and off).
    class _DefinedForQitReform26(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_earned_income(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_qit_adjusted_earned_income)

    mixed_sit = {
        "people": {
            "de_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
            },
            "de_b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
            },
            "ok_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000.0},
            },
        },
        "marital_units": {
            "m_de": {
                "members": ["de_a", "de_b"],
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                    PERIOD: True
                },
                "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                    PERIOD: 7
                },
            },
            "m_ok": {"members": ["ok_a"]},
        },
        "households": {
            "h_de": {"members": ["de_a", "de_b"], "state_code": {YEAR: "DE"}},
            "h_ok": {"members": ["ok_a"], "state_code": {YEAR: "OK"}},
        },
    }
    for first_var in (
        "ok_medicaid_ltss_income_trust_invalid",
        "medicaid_ltss_qit_adjusted_earned_income",
    ):
        for trace_flag in (False, True):
            s_ord = _batch6_sim(
                reform=_DefinedForQitReform26,
                situation=mixed_sit,
            )
            if trace_flag:
                s_ord.trace = True
            s_ord.calculate(first_var, PERIOD)
            assert list(
                s_ord.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
            ) == [True, True, True]

    # P1 #2: Reformed $2,500 special income limit with $2,700 OK income deposited to QIT
    # produces identical eligibility regardless of whether assistance_unit_size or
    # special_income_limit is calculated first!
    class _Sil2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 SIL"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_special_income_limit)

    ok_sil_sit = {
        "people": {
            "de_a": mixed_sit["people"]["de_a"],
            "de_b": mixed_sit["people"]["de_b"],
            "ok_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            },
        },
        "marital_units": mixed_sit["marital_units"],
        "households": mixed_sit["households"],
    }
    s_aus_first = _batch6_sim(reform=_Sil2500Reform, situation=ok_sil_sit)
    s_aus_first.calculate("medicaid_ltss_assistance_unit_size", PERIOD)
    ok_elig_aus_first = bool(
        s_aus_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2]
    )

    s_sil_first = _batch6_sim(reform=_Sil2500Reform, situation=ok_sil_sit)
    s_sil_first.calculate("medicaid_ltss_special_income_limit", PERIOD)
    ok_elig_sil_first = bool(
        s_sil_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2]
    )
    assert ok_elig_aus_first is True
    assert ok_elig_sil_first is True

    # P1 #3: Upstream edits (age 64->65 via is_ssi_aged, unemployment_compensation ->
    # total_unemployment_compensation, and state_fips CA->OK via state_code) invalidate cached LTSS eligibility.
    sim_ky_up = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_fips": {YEAR: 6}}},
        }
    )
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # CA (6) -> OK (40): still age 64 (not ABD) -> False
    sim_ky_up.set_input("state_fips", YEAR, [40])
    assert sim_ky_up.calculate("state_code", YEAR).decode_to_str()[0] == "OK"
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Age 64 -> 65: activates is_ssi_aged -> True!
    sim_ky_up.set_input("age", YEAR, [65.0])
    assert bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Add $48,000 annual unemployment compensation ($4,000/mo > $2,982) -> False!
    sim_ky_up.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #4: Read-only sparse timing resolution returns non-writeable array and keeps _fast_cache populated.
    class _NoFormulaKySep26(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_institutional_separation(Variable):
                formula = None

            self.update_variable(ky_medicaid_ltss_is_month_of_institutional_separation)

    sim_ro = _batch6_sim(
        reform=_NoFormulaKySep26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        },
    )
    arr_ro = sim_ro.calculate(
        "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
    )
    assert list(arr_ro.astype(bool)) == [True, False]
    assert arr_ro.flags.writeable is False
    # Fast-cache entry remains populated after holder cache write.
    from policyengine_core import periods as _pe_p

    assert (
        "ky_medicaid_ltss_is_month_of_institutional_separation",
        _pe_p.period("2026-08"),
    ) in getattr(sim_ro, "_fast_cache", {})


def test_batch6_round27_regressions():
    """Verify all 4 Batch 6 Round-27 fixes (metadata-only SIL reform & abolition, sparse KY timing fast-cache invalidation, non-input cache preservation, read-only equal-valued sparse result)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Metadata-only defined_for + default_value=$2,500 SIL reform is honored by OK trust validator in both orders.
    class _OkMetaSilReform(Reform):
        def apply(self):
            class ok_never_true(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Never true"
                default_value = False

            if "ok_never_true" not in self.variables:
                self.add_variable(ok_never_true)

            class medicaid_ltss_special_income_limit(Variable):
                defined_for = "ok_never_true"
                default_value = 2_500.0

            self.update_variable(medicaid_ltss_special_income_limit)

    ok_meta_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
    }
    for first_v in (
        "ok_medicaid_ltss_income_trust_invalid",
        "is_medicaid_ltss_income_eligible",
    ):
        s_m = _batch6_sim(reform=_OkMetaSilReform, situation=ok_meta_sit)
        _ = s_m.calculate(first_v, PERIOD)
        assert not bool(
            s_m.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
        )
        assert bool(s_m.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #1b: Direct SIL input does NOT bypass Core's abolition of medicaid_ltss_special_income_limit.
    class _OkSilAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_special_income_limit.update(
                start="2026-01-01", value=True
            )

    s_ab = _batch6_sim(
        reform=_OkSilAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_special_income_limit": {PERIOD: 2_982.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        },
    )
    # With SIL abolished (0), $2,000 > $0 -> trust is valid (not invalid)!
    assert not bool(s_ab.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0])

    # P1 #2: Sparse KY timing flag refreshes after changing initial_eligibility_determination to False.
    sim_ky_sp = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert [
        bool(x)
        for x in sim_ky_sp.calculate(
            "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    ] == [False, True]
    sim_ky_sp.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [False, False]
    )
    assert [
        bool(x)
        for x in sim_ky_sp.calculate(
            "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    ] == [False, False]

    # P1 #3: Broad invalidation does NOT promote a raw cache entry into to_input_dict().
    sim_raw = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OR"}}},
        }
    )
    or_h = sim_raw.get_holder("medicaid_ltss_reported_gross_unearned_income")
    or_h.put_in_cache(np.array([33.0], dtype=np.float32), pe_p.period(PERIOD))
    or_h.put_in_cache(
        np.array([396.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    sim_raw.set_input("age", YEAR, [76])
    inp_dict = sim_raw.to_input_dict()
    assert "medicaid_ltss_reported_gross_unearned_income" not in inp_dict
    assert (
        "medicaid_ltss_reported_gross_unearned_income",
        "default",
        pe_p.period(PERIOD),
    ) not in getattr(sim_raw, "_user_input_keys", set())
    assert float(or_h.get_array(pe_p.period(PERIOD))[0]) == 33.0

    # P2 #4: Equal-valued sparse timing result is read-only after make_read_only().
    sim_eq = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    if hasattr(sim_eq, "make_read_only"):
        sim_eq.make_read_only()
    arr_eq = sim_eq.calculate(
        "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
    )
    assert arr_eq.flags.writeable is False


def test_batch6_round28_regressions():
    """Verify Batch 6 Round-28/29/30 fixes: OK exact $0 SIL (end reform / direct zero) & abolition+default=$2,500, disk-backed & same-tier raw cache provenance, child-branch monthly input preservation on annual invalidation, AR annual LTCI axis isolation with mixed monthly inputs, and KY CSRA formula-free uprating reform."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: OK end reform making SIL=$0 honors $0 (trust valid for $2,700).
    class _OkEndSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                end = "2025-12-31"

            self.update_variable(medicaid_ltss_special_income_limit)

    ok_sit_base = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
    }
    for first_v in (
        "medicaid_ltss_special_income_limit",
        "ok_medicaid_ltss_income_trust_invalid",
    ):
        s_end = _batch6_sim(reform=_OkEndSilReform, situation=ok_sit_base)
        _ = s_end.calculate(first_v, PERIOD)
        assert not bool(
            s_end.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
        )

    # P1 #1b: Direct zero SIL input honors $0 (trust valid for $2,700).
    s_zero = Simulation(
        situation={
            "people": {
                "a": {
                    **ok_sit_base["people"]["a"],
                    "medicaid_ltss_special_income_limit": {PERIOD: 0.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert not bool(
        s_zero.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )

    # P1 #1c: Abolition + reformed default_value=$2,500 uses $2,500 (invalid for $2,000, valid for $2,700).
    class _OkAbolDef2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                default_value = 2_500.0

            self.update_variable(medicaid_ltss_special_income_limit)
            self.parameters.gov.abolitions.medicaid_ltss_special_income_limit.update(
                start="2026-01-01", value=True
            )

    for inc, expected_invalid in ((2_000.0, True), (2_700.0, False)):
        s_ad = _batch6_sim(
            reform=_OkAbolDef2500Reform,
            situation={
                "people": {
                    "a": {
                        **ok_sit_base["people"]["a"],
                        "medicaid_ltss_reported_gross_unearned_income": {PERIOD: inc},
                        "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: inc},
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
            },
        )
        assert (
            bool(s_ad.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0])
            is expected_invalid
        )

    # P1 #2: Genuine disk user input (123) shadowed by raw memory cache (999) is NOT overwritten by 999 during invalidation.
    class _DiskMock:
        def __init__(self):
            self._data = {}
            self._derived = {}
            self._files = {}
            self._sequence_numbers = {}

        def put(
            self,
            value,
            period,
            branch_name="default",
            derived=False,
            sequence_number=None,
        ):
            self._data[(branch_name, period)] = value.copy()
            self._derived[(branch_name, period)] = bool(derived)
            self._files[f"{branch_name}_{period}"] = True
            if sequence_number is not None:
                self._sequence_numbers[(branch_name, period)] = sequence_number

        def get(self, period, branch_name="default"):
            return self._data.get((branch_name, period))

        def has(self, period, branch_name="default"):
            return (branch_name, period) in self._data

        def is_derived(self, period, branch_name="default"):
            return self._derived.get((branch_name, period), False)

        def delete(self, period=None, branch_name="default"):
            for k in list(self._data.keys()):
                if k[0] == branch_name and (
                    period is None
                    or (k[1].start >= period.start and k[1].stop <= period.stop)
                ):
                    self._data.pop(k, None)
                    self._derived.pop(k, None)
                    self._files.pop(f"{k[0]}_{k[1]}", None)

        def get_known_periods(self, branch_name="default"):
            return [k[1] for k in self._data.keys() if k[0] == branch_name]

        def get_known_branch_periods(self):
            return list(self._data.keys())

        def _forget_dropped_keys(self):
            pass

    sim_dm = Simulation(situation=ok_sit_base)
    h_u = sim_dm.get_holder("medicaid_ltss_reported_gross_unearned_income")
    h_u._disk_storage = _DiskMock()
    sim_dm.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [123.0])
    h_u._disk_storage.put(
        np.array([123.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u._user_input_storage = {("default", PERIOD): (pe_p.period(PERIOD), {"disk"})}
    h_u._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    sim_dm.set_input("age", YEAR, [76])
    assert float(h_u.get_array(pe_p.period(PERIOD))[0]) == 123.0

    # R29 P1 #1: Overwriting a $123 user input with a raw $999 cache value in the SAME
    # tier + overlapping annual cache must NOT promote $999 to an exported user input
    # after an age update (`to_input_dict()` must continue to omit the monthly slot).
    sim_same_tier = Simulation(situation=ok_sit_base)
    h_st = sim_same_tier.get_holder("medicaid_ltss_reported_gross_unearned_income")
    sim_same_tier.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [123.0]
    )
    h_st.put_in_cache(
        np.array([999.0], dtype=np.float32), pe_p.period(PERIOD), derived=False
    )
    h_st.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    in_before = sim_same_tier.to_input_dict()
    assert PERIOD not in in_before.get(
        "medicaid_ltss_reported_gross_unearned_income", {}
    )
    sim_same_tier.set_input("age", YEAR, [76])
    in_after = sim_same_tier.to_input_dict()
    assert PERIOD not in in_after.get(
        "medicaid_ltss_reported_gross_unearned_income", {}
    )
    # Also confirm the raw $999 cache survived (was preserved, not deleted).
    assert float(h_st.get_array(pe_p.period(PERIOD))[0]) == 999.0

    # R30 P1 #1: Annual cache invalidation on child branch preserves child's July override ($4,321) over parent ($123).
    sim_ch_p1 = Simulation(
        situation={
            "people": {
                "a": {
                    **ok_sit_base["people"]["a"],
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 123.0 for m in range(1, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    ch_b = sim_ch_p1.get_branch("child_july_ov")
    ch_b.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [4_321.0])
    _ = ch_b.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    ch_b.set_input("unemployment_compensation", YEAR, [1_000.0])
    assert float(
        ch_b.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_321.0)

    # R30 P1 #2: Annual LTCI axis on applicant A ($12,000/yr -> $1,000/mo) is NOT zeroed in July by applicant B's July $100 input.
    sim_ltci_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "index": 0,
                        "count": 1,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                    }
                ]
            ],
        }
    )
    # A gets $1,000 July LTCI -> $3,500 - $1,000 = $2,500 <= $2,982 -> PASS.
    assert bool(sim_ltci_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R30 P1 #3: KY CSRA formula-free uprating reform ($50,000 June -> $51,158.39 July) passes $52,500 resources.
    class _KyCsraUprateReform(Reform):
        def apply(self):
            from policyengine_us.entities import Person as _Person
            from policyengine_core.periods import MONTH as _MONTH

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = _Person
                definition_period = _MONTH
                label = "Medicaid LTSS CSRA"
                uprating = "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.mmmna.minimum"

            self.variables.pop("medicaid_ltss_csra", None)
            if self.get_variable(medicaid_ltss_csra.__name__) is None:
                self.add_variable(medicaid_ltss_csra)
            else:
                self.update_variable(medicaid_ltss_csra)

    sim_ky_up = _batch6_sim(
        reform=_KyCsraUprateReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-06": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-06": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_csra": {"2026-06": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 40_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 30_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert bool(sim_ky_up.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # R31 P1 #1: Backdated June 2026 edit on same variable preserves explicit 2027 monthly inputs after caching 2027 aggregate.
    sim_bd = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {"2027-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2027-07": "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2027-{m:02d}": 4_321.0 for m in range(1, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2026": "AR", "2027": "AR"}}
            },
        }
    )
    sim_bd.calculate("medicaid_ltss_reported_gross_unearned_income", "2027")
    sim_bd.set_input("medicaid_ltss_reported_gross_unearned_income", "2026-06", [100.0])
    assert float(
        sim_bd.calculate("medicaid_ltss_reported_gross_unearned_income", "2027-07")[0]
    ) == pytest.approx(4_321.0)

    # R31 P1 #2, #3, #5: Annual input + annual axis with B's July input; parallel annual + July axes preserving July; non-January year:2026-02 axis.
    sim_ax_23 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_900.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                ]
            ],
        }
    )
    ar_jul_ltci = sim_ax_23.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(ar_jul_ltci[0]) == pytest.approx(800.0)
    assert float(ar_jul_ltci[2]) == pytest.approx(1_000.0)
    ar_elig = sim_ax_23.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    # Scenario 0: $3,900 - $800 = $3,100 > $2,982 -> FAIL; Scenario 1: $3,900 - $1,000 = $2,900 <= $2,982 -> PASS.
    assert (not bool(ar_elig[0])) and bool(ar_elig[2])

    # R31 P1 #5: Non-January year:2026-02 axis expands to Feb 2026..Jan 2027 (not Jan 2026).
    sim_ax_feb = Simulation(
        situation={
            "people": {
                "a": {"age": {"2026": 75, "2027": 76}},
                "b": {
                    "age": {"2026": 75, "2027": 76},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "AR", "2027": "AR"}},
                "h2": {"members": ["b"], "state_code": {"2026": "AR", "2027": "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "year:2026-02",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert float(
        sim_ax_feb.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(0.0)
    assert float(
        sim_ax_feb.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0]
    ) == pytest.approx(1_000.0)

    # R31 P1 #6 & #7: Explicit CSRA uprating works with auto_carry_over_input_variables=False
    # AND keeps float32 NEP-50 multiplication so $49,435.51 -> $50,580.8244 fails $52,580.83 exact-cent resources.
    sim_ky_up.tax_benefit_system.auto_carry_over_input_variables = False
    sim_ky_no_co = Simulation(
        tax_benefit_system=sim_ky_up.tax_benefit_system,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {"2026-06": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {"2026-06": 49_435.51},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_580.83},
                },
                "c": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 40_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 30_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
                "m3": {"members": ["c"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
                "h3": {"members": ["c"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    res_up = sim_ky_no_co.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert bool(res_up[0]) and (not bool(res_up[1])) and bool(res_up[2])
