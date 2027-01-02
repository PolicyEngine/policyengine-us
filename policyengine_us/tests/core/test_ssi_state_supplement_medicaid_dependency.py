import numpy as np
import pytest

from policyengine_us import Simulation

from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
)


def situation(year, state="IN"):
    people = {
        "recipient": {
            "age": {year: 45},
            "meets_ssi_disability_criteria": {year: True},
            "ssi_lives_in_medical_treatment_facility": {year: True},
            "ssi_medicaid_pays_majority_of_care": {year: True},
        },
        "adult": {
            "age": {year: 40},
            "employment_income": {year: 5_000},
            # Workfare satisfies SNAP's work test without supplying the
            # independent hours/income exemptions in Medicaid's calculation.
            "is_snap_workfare_participant": {year: True},
        },
    }
    return {
        "people": people,
        **{
            entity: {name: {"members": [name]} for name in people}
            for entity in ("tax_units", "spm_units", "families")
        },
        "households": {
            name: {"members": [name], "state_code": {year: state}} for name in people
        },
    }


@pytest.mark.parametrize("year", [2027, 2030, 2035])
@pytest.mark.parametrize(
    "state,benefit",
    [("IN", "in_ssp"), ("KS", "ks_sspp"), ("CO", "co_state_supplement")],
)
def test_ssp_snap_medicaid_calculation_order(year, state, benefit):
    """YAML cannot express repeated calculations in different orders."""
    variables = (benefit, "snap", "medicaid_enrolled")
    results = []
    for order in (variables, variables[::-1]):
        simulation = Simulation(situation=situation(year, state))
        results.append({name: simulation.calculate(name, year) for name in order})
        # The temporary SSP calculation must not retain a population-sized branch.
        assert not any(
            "ssi_state_supplement_medicaid" in name for name in simulation.branches
        )
    for name in variables:
        np.testing.assert_array_equal(results[0][name], results[1][name])
    assert results[0][benefit][0] > 0
    assert results[0]["snap"][1] > 0
    # Kansas does not cover this childless adult through Medicaid expansion;
    # SNAP pass-through does not replace Medicaid's category requirement.
    # Colorado AND-CS reads Medicaid enrollment for its deeming exemption
    # (9 CCR 2503-5 3.549(F)).
    assert results[0]["medicaid_enrolled"].tolist() == [True, state != "KS"]


def co_couple(year, snap_input):
    """A disabled AND-CS client and a spouse with an $800/month pension whose
    Medicaid community engagement exemption is SNAP receipt."""
    unit = {"members": ["client", "spouse"]}
    spm_unit = dict(unit)
    if snap_input:
        spm_unit["snap"] = {year: 1_200}
    return {
        "people": {
            "client": {
                "age": {year: 45},
                "is_disabled": {year: True},
                "meets_ssi_disability_criteria": {year: True},
            },
            "spouse": {
                "age": {year: 40},
                "pension_income": {year: 9_600},
                # Subject to SNAP's work requirement, so SNAP receipt passes
                # through to Medicaid's community engagement requirement.
                "is_snap_workfare_participant": {year: True},
            },
        },
        "tax_units": {"unit": unit},
        "marital_units": {"unit": unit},
        "families": {"unit": unit},
        "spm_units": {"unit": spm_unit},
        "households": {"unit": {**unit, "state_code": {year: "CO"}}},
    }


@pytest.mark.parametrize("snap_input", [False, True])
def test_co_and_cs_spouse_medicaid_through_snap(snap_input):
    """9 CCR 2503-5 3.549(F) deems nothing from a spouse enrolled in Medicaid
    with income within the SSI limit. Here enrollment rests on SNAP receipt
    (42 CFR 435.554(c)(7)), and SNAP counts AND-CS as income. The exemption,
    and so the supplement, must not depend on which of AND-CS, SNAP and
    Medicaid is calculated first."""
    year = 2030
    variables = ("co_state_supplement", "snap", "medicaid_enrolled")
    results = []
    for order in (variables, variables[::-1]):
        simulation = Simulation(situation=co_couple(year, snap_input))
        result = {name: simulation.calculate(name, year) for name in order}
        result["exempt"] = simulation.calculate(
            "co_state_supplement_deeming_exempt", f"{year}-01"
        )
        results.append(result)
        assert not any(
            "co_adult_financial_medicaid" in name for name in simulation.branches
        )
    for name in results[0]:
        np.testing.assert_array_equal(results[0][name], results[1][name])
    assert results[0]["medicaid_enrolled"].tolist() == [True, True]
    assert results[0]["exempt"].tolist() == [True, True]
    # SSI deems the spouse's pension; AND-CS does not, so the client is paid.
    assert results[0]["co_state_supplement"][0] > 0


def co_oap_couple(year, snap=None):
    """An Old Age Pension client whose spouse is a SNAP workfare participant."""
    people = {
        "client": {"age": {year: 62}},
        "spouse": {
            "age": {year: 40},
            "employment_income": {year: 5_000},
            "is_snap_workfare_participant": {year: True},
        },
    }
    unit = {"unit": {"members": list(people)}}
    spm_units = {"unit": {"members": list(people)}}
    if snap is not None:
        spm_units["unit"]["snap"] = {year: snap}
    return {
        "people": people,
        **{entity: unit for entity in ("tax_units", "marital_units", "families")},
        "spm_units": spm_units,
        "households": {"unit": {"members": list(people), "state_code": {year: "CO"}}},
    }


@pytest.mark.parametrize("year", [2027, 2030, 2035])
@pytest.mark.parametrize("snap", [None, 12])
def test_co_oap_snap_medicaid_calculation_order(year, snap):
    """Colorado OAP reads the spouse's Medicaid enrollment to decide whether the
    spouse's income is deemed (9 CCR 2503-5 3.534(C)), and SNAP counts OAP as
    income. The spouse is enrolled through SNAP's pass-through from the
    community engagement requirement, with SNAP computed or supplied, and
    earns $5,000/year, well within the OAP limit, so nothing is deemed and the
    client gets the full 1,032/month in either order. YAML cannot express
    repeated calculations in different orders."""
    variables = ("co_oap", "snap", "medicaid_enrolled")
    results = []
    for order in (variables, variables[::-1]):
        simulation = Simulation(situation=co_oap_couple(year, snap))
        results.append({name: simulation.calculate(name, year) for name in order})
        assert not any("_medicaid_" in name for name in simulation.branches)
    for name in variables:
        np.testing.assert_array_equal(results[0][name], results[1][name])
    assert results[0]["medicaid_enrolled"].tolist() == [True, True]
    assert results[0]["co_oap"][0] == pytest.approx(12_384)
    assert results[0]["snap"][0] > 0


def test_co_oap_medicaid_without_a_consistent_outcome():
    """A household with no self-consistent outcome resolves the same way in
    either order. The client's spouse, 40, earns $5,000/year and is a SNAP
    workfare participant; an unrelated adult in the same SNAP unit has a
    $31,250/year pension. With the spouse's income deemed, OAP is lower and
    the unit gets SNAP, which enrolls the spouse in Medicaid through the
    pass-through; with the spouse exempt, OAP is higher and the unit gets no
    SNAP. co_adult_financial_medicaid_enrolled decides enrollment on the SNAP received
    while the spouse's income is still deemed, so the spouse is exempt and
    the client gets the full 1,032/month. Colorado ends no coverage over the
    community engagement requirement before July 2027. Both adults aged 40
    have a July renewal, which makes the requirement count for them."""
    year = 2027
    people = {
        "client": {"age": {year: 62}},
        "spouse": {
            "age": {year: 40},
            "employment_income": {year: 5_000},
            "is_snap_workfare_participant": {year: True},
            "medicaid_community_engagement_review": {f"{year}-07": "RENEWAL"},
        },
        "adult": {
            "age": {year: 40},
            "pension_income": {year: 31_250},
            "is_snap_workfare_participant": {year: True},
            "medicaid_community_engagement_review": {f"{year}-07": "RENEWAL"},
        },
    }
    couple = {"members": ["client", "spouse"]}
    single = {"members": ["adult"]}
    everyone = {"members": list(people)}
    situation = {
        "people": people,
        **{
            entity: {"couple": couple, "single": single}
            for entity in ("tax_units", "marital_units", "families")
        },
        "spm_units": {"unit": everyone},
        "households": {"unit": {**everyone, "state_code": {year: "CO"}}},
    }
    variables = ("co_oap", "snap", "medicaid_enrolled")
    results = []
    for order in (variables, variables[::-1]):
        simulation = Simulation(situation=situation)
        results.append({name: simulation.calculate(name, year) for name in order})
    for name in variables:
        np.testing.assert_array_equal(results[0][name], results[1][name])
    assert results[0]["co_oap"][0] == pytest.approx(12_384)


def test_co_oap_medicaid_branch_keeps_reported_coverage():
    """Reported Medicaid coverage holds inside the branch. Two OAP couples and
    an unrelated adult with a $14,000/year pension share one SNAP unit. Spouse
    A reports Medicaid coverage, so A's client gets the full 1,032/month.
    Spouse B, 40, earns $5,000/year as a SNAP workfare participant. With A's
    income exempt the unit gets no SNAP, so B has no route to Medicaid and
    B's earnings are deemed: (5,000 / 12 - 65) / 2 = 175.83/month, a grant
    of 856.17 paid as 856 (3.581(E)), from July on. Colorado ends no
    coverage over the community engagement requirement before July 2027. The
    three adults aged 40 have a July renewal, which makes the requirement
    count for them. It also shows that B had Medicaid from January to June,
    so B's client gets 6 x 1,032 + 6 x 856 = 11,328/year."""
    year = 2027
    people = {
        "client_a": {"age": {year: 62}},
        "spouse_a": {
            "age": {year: 40},
            "employment_income": {year: 5_000},
            "is_snap_workfare_participant": {year: True},
            "receives_medicaid": {year: True},
            "takes_up_medicaid_if_eligible": {year: False},
            "medicaid_community_engagement_review": {f"{year}-07": "RENEWAL"},
        },
        "client_b": {"age": {year: 62}},
        "spouse_b": {
            "age": {year: 40},
            "employment_income": {year: 5_000},
            "is_snap_workfare_participant": {year: True},
            "medicaid_community_engagement_review": {f"{year}-07": "RENEWAL"},
        },
        "adult": {
            "age": {year: 40},
            "pension_income": {year: 14_000},
            "is_snap_workfare_participant": {year: True},
            "medicaid_community_engagement_review": {f"{year}-07": "RENEWAL"},
        },
    }
    units = {
        "a": {"members": ["client_a", "spouse_a"]},
        "b": {"members": ["client_b", "spouse_b"]},
        "adult": {"members": ["adult"]},
    }
    everyone = {"members": list(people)}
    situation = {
        "people": people,
        **{entity: units for entity in ("tax_units", "marital_units", "families")},
        "spm_units": {"unit": everyone},
        "households": {"unit": {**everyone, "state_code": {year: "CO"}}},
    }
    variables = ("co_oap", "snap", "medicaid_enrolled")
    results = []
    for order in (variables, variables[::-1]):
        simulation = Simulation(situation=situation)
        results.append({name: simulation.calculate(name, year) for name in order})
    for name in variables:
        np.testing.assert_array_equal(results[0][name], results[1][name])
    assert results[0]["co_oap"][0] == pytest.approx(12_384)
    assert results[0]["co_oap"][2] == pytest.approx(11_328)


@pytest.mark.parametrize(
    "variable",
    ["medicaid_enrolled", "is_medicaid_eligible", "takes_up_medicaid_if_eligible"],
)
@pytest.mark.parametrize(
    "state,eligibility", [("IN", "in_ssp_sapn_eligible"), ("KS", "ks_sspp_eligible")]
)
def test_ssp_preserves_medicaid_inputs_set_after_initialization(
    variable, state, eligibility
):
    """Simulation.set_input overrides must survive the private SSP calculation."""
    simulation = Simulation(situation=situation(2030, state))
    simulation.set_input(variable, 2030, [False, True])
    assert simulation.calculate(eligibility, "2030-01").tolist() == [
        False,
        False,
    ]
    assert simulation.calculate(variable, 2030).tolist() == [False, True]


SSP = {"IN": ("in_ssp", "in_ssp_sapn_eligible"), "KS": ("ks_sspp", "ks_sspp_eligible")}
SSP_MEDICAID = "medicaid_enrolled_for_ssi_state_supplement"
PASS_THROUGH = "medicaid_community_engagement_pass_through_eligible"
# Variables a caller may calculate before the SSP's Medicaid enrollment, each
# with the period it is asked for.
CALCULATED_FIRST = {
    "medicaid_enrolled": 2027,
    "is_medicaid_eligible": 2027,
    PASS_THROUGH: "2027-01",
    "snap": "2027-01",
    "in_ssp": "2027-01",
    "ks_sspp": "2027-01",
}


def supplied_situation(state, supplied, year=2027):
    """``situation`` with one value on the SNAP-SSP-Medicaid cycle supplied.

    Supplying SNAP or the pass-through means calculating medicaid_enrolled no
    longer runs the SSP on the way, so medicaid_enrolled can be stored before
    the SSP's Medicaid enrollment is first asked for.
    """
    data = situation(year, state)
    if supplied == "snap":
        data["spm_units"]["recipient"]["snap"] = {year: 0}
        data["spm_units"]["adult"]["snap"] = {year: 1_200}
    elif supplied == "pass_through":
        data["people"]["adult"][PASS_THROUGH] = {f"{year}-01": True}
    elif supplied == "medicaid_enrolled":
        data["people"]["recipient"]["medicaid_enrolled"] = {year: True}
        data["people"]["adult"]["medicaid_enrolled"] = {year: True}
    return data


def test_ssp_medicaid_enrollment_does_not_depend_on_calculation_order():
    hypothesis = pytest.importorskip("hypothesis")
    st = pytest.importorskip("hypothesis.strategies")

    @hypothesis.settings(max_examples=6, deadline=None, derandomize=True)
    # The reproducing case: with SNAP supplied, the SNAP pass-through adult's SSP
    # enrollment was False asked alone, but True once medicaid_enrolled, which
    # keeps the pass-through, had been calculated.
    @hypothesis.example(state="IN", supplied="snap", first=["medicaid_enrolled"])
    @hypothesis.given(
        state=st.sampled_from(["IN", "KS"]),
        supplied=st.sampled_from([None, "snap", "pass_through", "medicaid_enrolled"]),
        first=st.lists(
            st.sampled_from(list(CALCULATED_FIRST)), unique=True, max_size=4
        ),
    )
    def check_order(state, supplied, first):
        benefit, eligibility = SSP[state]
        fresh = Simulation(situation=supplied_situation(state, supplied))
        simulation = Simulation(situation=supplied_situation(state, supplied))
        for name in first:
            simulation.calculate(name, CALCULATED_FIRST[name])
        for name, year in (
            (SSP_MEDICAID, 2027),
            (eligibility, "2027-01"),
            (benefit, 2027),
        ):
            np.testing.assert_array_equal(
                simulation.calculate(name, year), fresh.calculate(name, year)
            )

    check_order()


@pytest.mark.parametrize("route", ["snap", "tanf"])
@pytest.mark.parametrize("first", [(), ("medicaid_enrolled",)])
def test_pass_through_adult_drops_the_exclusion_in_either_order(route, first):
    """The adult is enrolled in Medicaid only through the SNAP or TANF
    exclusion from the community engagement requirement. SNAP is supplied, so
    medicaid_enrolled can be stored first. The SSP's enrollment drops the
    exclusion whether or not medicaid_enrolled was calculated first."""
    data = supplied_situation("IN", "snap")
    if route == "tanf":
        data["people"]["adult"].pop("is_snap_workfare_participant")
        data["spm_units"]["adult"]["snap"] = {2027: 0}
        data["spm_units"]["adult"]["receives_tanf"] = {2027: True}
        data["spm_units"]["adult"]["meets_tanf_work_requirements"] = {2027: True}
    simulation = Simulation(situation=data)
    for name in first:
        simulation.calculate(name, CALCULATED_FIRST[name])
    assert simulation.calculate(SSP_MEDICAID, 2027).tolist() == [True, False]
    assert simulation.calculate("medicaid_enrolled", 2027).tolist() == [True, True]


@pytest.mark.parametrize("first", [(), ("medicaid_enrolled",)])
def test_ssi_recipient_in_the_adult_group_gets_the_same_sapn_in_either_order(first):
    """A reform that ends Indiana's Medicaid coverage of SSI recipients puts
    this 40-year-old, institutionalized SSI recipient with no disability
    finding in the adult group, where the community engagement requirement
    applies; ``is_ssi_recipient_for_medicaid: False`` does the same here. The
    recipient is exempt through the supplied SNAP pass-through."""
    year = 2027
    people = {
        "recipient": {
            "age": {year: 40},
            "receives_ssi": {year: True},
            "ssi": {f"{year}-01": 30},
            "is_ssi_recipient_for_medicaid": {year: False},
            "ssi_lives_in_medical_treatment_facility": {year: True},
            "ssi_medicaid_pays_majority_of_care": {year: True},
            PASS_THROUGH: {f"{year}-01": True},
        }
    }
    unit = {"unit": {"members": ["recipient"]}}
    simulation = Simulation(
        situation={
            "people": people,
            **{e: unit for e in ("tax_units", "spm_units", "families")},
            "households": {
                "unit": {"members": ["recipient"], "state_code": {year: "IN"}}
            },
        }
    )
    for name in first:
        simulation.calculate(name, CALCULATED_FIRST[name])
    # Ask for the SSP before medicaid_enrolled, so that with nothing
    # calculated first this is the order in which the SSP comes first.
    assert simulation.calculate(SSP_MEDICAID, year).tolist() == [True]
    assert simulation.calculate("in_ssp_sapn_eligible", f"{year}-01").tolist() == [True]
    # January is $52 - $30. All 12 months reach the $22 individual cap.
    assert simulation.calculate("in_ssp_sapn", f"{year}-01").tolist() == [22]
    assert simulation.calculate("in_ssp", year).tolist() == [264]
    assert simulation.calculate("medicaid_category", year).decode_to_str().tolist() == [
        "ADULT"
    ]
    assert simulation.calculate("medicaid_enrolled", year).tolist() == [True]


@pytest.mark.parametrize("year", [2027, 2030, 2035])
def test_future_poverty_in_all_states(year):
    """Exercise state benefit dependencies together, as a national dataset does."""
    people, households, groups = {}, {}, {}
    territories = {"GU", "MP", "PW", "PR", "VI", "AA", "AE", "AP"}
    for state in StateCode:
        if state.name in territories:
            continue
        for role, data in situation(year)["people"].items():
            name = f"{state.name}_{role}"
            people[name] = data
            groups[name] = {"members": [name]}
            households[name] = {
                "members": [name],
                "state_code": {year: state.name},
            }
        child = f"{state.name}_child"
        adult = f"{state.name}_adult"
        people[child] = {
            "age": {year: 8},
            "is_tax_unit_dependent": {year: True},
        }
        groups[adult]["members"].append(child)
        households[adult]["members"].append(child)
    simulation = Simulation(
        # These synthetic state fixtures do not choose a county. Exercise the
        # real poverty calculation using its explicit national threshold mode.
        spm={"geography_kind": "national"},
        situation={
            "people": people,
            "households": households,
            **{entity: groups for entity in ("tax_units", "spm_units", "families")},
        },
    )
    poor = simulation.calculate("spm_unit_is_in_spm_poverty", year)
    assert poor.dtype == np.dtype(bool)
    assert poor.size == len(groups)
    assert np.isfinite(simulation.calculate("spm_unit_benefits", year)).all()


def side_by_side(*situations):
    """The households of several situations in one simulation."""
    merged = {}
    for number, data in enumerate(situations):
        name = f"{number}_{{}}".format
        for entity, members in data.items():
            for key, values in members.items():
                values = dict(values)
                if "members" in values:
                    values["members"] = [name(person) for person in values["members"]]
                merged.setdefault(entity, {})[name(key)] = values
    return merged


def one_adult(year, state, **inputs):
    unit = {"unit": {"members": ["adult"]}}
    return {
        "people": {"adult": {name: {year: value} for name, value in inputs.items()}},
        **{entity: unit for entity in ("tax_units", "marital_units", "families")},
        "spm_units": unit,
        "households": {"unit": {"members": ["adult"], "state_code": {year: state}}},
    }


# Nebraska, Montana and Iowa apply the community engagement requirement to some
# 2026 applications and renewals, before the nationwide start.
EARLY_REVIEWS = [
    one_adult(
        2026,
        state,
        age=40,
        employment_income=5_000,
        is_snap_workfare_participant=True,
        medicaid_community_engagement_review=review,
    )
    for state, review in (
        ("NE", "RENEWAL"),
        ("MT", "APPLICATION"),
        ("IA", "APPLICATION"),
    )
]


def test_early_work_requirement_keeps_other_households_as_they_are_alone():
    """One application or renewal under the early rules makes Medicaid read
    SNAP for everyone in the simulation. Each household still gets what it gets
    alone, in either order. YAML cannot express either comparison."""
    # Without Medicaid, the spouse's income is deemed and lowers the grant.
    declines = co_oap_couple(2026)
    declines["people"]["spouse"]["takes_up_medicaid_if_eligible"] = {2026: False}
    facility_resident = dict(
        age=45,
        meets_ssi_disability_criteria=True,
        ssi_lives_in_medical_treatment_facility=True,
        ssi_medicaid_pays_majority_of_care=True,
    )
    households = [
        *EARLY_REVIEWS,
        co_couple(2026, snap_input=False),
        co_oap_couple(2026),
        declines,
        *(one_adult(2026, state, **facility_resident) for state in ("IN", "KS", "UT")),
        one_adult(2026, "OH", age=65, oh_rss_certified=True),
    ]
    benefits = (
        "co_state_supplement",
        "co_oap",
        "in_ssp",
        "ks_sspp",
        "ut_dhhs_ssp",
        "oh_rss",
    )
    variables = (*benefits, "snap", "medicaid_enrolled")
    alone = [Simulation(situation=data) for data in households]
    expected = {
        name: np.concatenate([single.calculate(name, 2026) for single in alone])
        for name in variables
    }
    for benefit in benefits:
        assert expected[benefit].sum() > 0, benefit
    enrolled, declined = (
        single.calculate("co_oap", 2026)[0] for single in (alone[4], alone[5])
    )
    assert 0 < declined < enrolled
    for order in (variables, variables[::-1]):
        together = Simulation(situation=side_by_side(*households))
        for name in order:
            np.testing.assert_allclose(
                together.calculate(name, 2026), expected[name], atol=0.01
            )
        in_effect = together.calculate("is_medicaid_work_requirement_in_effect", 2026)
        assert in_effect[:3].all() and not in_effect[3:].any()
        assert not any("_medicaid_" in name for name in together.branches)


def test_entered_snap_keeps_the_supplement_of_its_own_household():
    """A reform starts Indiana's early rules in July 2026. Two residents in
    Medicaid's adult group apply then, and TANF excludes both from the
    requirement. One household enters January SNAP, which breaks the dependency
    on SNAP, and gets 52 - 30 = 22 a month. Side by side, in either order, each
    household gets what it gets alone. YAML cannot express that comparison."""
    start = (
        "gov.hhs.medicaid.eligibility.work_requirements.early_enforcement_start_month"
    )
    reform = {f"{start}.application.IN": {"2026-01-01.2026-12-31": 7}}
    computed = one_adult(
        2026,
        "IN",
        age=40,
        receives_ssi=True,
        ssi=360,
        is_ssi_recipient_for_medicaid=False,
        ssi_lives_in_medical_treatment_facility=True,
        ssi_medicaid_pays_majority_of_care=True,
        medicaid_community_engagement_review="APPLICATION",
    )
    computed["spm_units"] = {
        "unit": {
            "members": ["adult"],
            "receives_tanf": {2026: True},
            "meets_tanf_work_requirements": {2026: True},
        }
    }
    entered = {
        **computed,
        "spm_units": {
            "unit": {**computed["spm_units"]["unit"], "snap": {"2026-01": 0}}
        },
    }

    def calculate(situation, variables):
        simulation = Simulation(situation=situation, reform=reform)
        results = {name: simulation.calculate(name, 2026) for name in variables}
        assert not any("_medicaid_" in name for name in simulation.branches)
        return results["in_ssp"].tolist()

    variables = ("in_ssp", "snap", "medicaid_enrolled")
    alone = {
        "entered": calculate(entered, variables),
        "computed": calculate(computed, variables),
    }
    assert alone["entered"] == [264]
    assert calculate(side_by_side(entered, computed), variables) == [
        *alone["entered"],
        *alone["computed"],
    ]
    assert calculate(side_by_side(computed, entered), variables[::-1]) == [
        *alone["computed"],
        *alone["entered"],
    ]
