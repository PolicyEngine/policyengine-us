from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wa.dcyf.eceap._applicant_parents import (
    named_parent_income,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_application_family_income_cents import (
    UNREPORTED_INCOME,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_care_arrangement import (
    WAECEAPCareArrangement,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_family_income import (
    eceap_countable_family_income,
)


def eceap_has_prior_income(person, prior_year, parameters):
    simulation = person.simulation
    p = parameters(prior_year)
    eceap = p.gov.states.wa.dcyf.eceap
    if "income_sources" not in eceap:
        return False
    # Look for income records, so prior-year demographics alone do not turn
    # missing income into zero. Include reported components of aggregate sources.
    income_variables = (
        *p.gov.household.market_income_sources,
        *eceap.income_sources,
        "unemployment_compensation",
        "social_security",
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
        "wa_eceap_child_support_paid",
        "wa_eceap_kinship_care_grant",
    )
    for name in income_variables:
        # The person-level market-income total excludes this household item.
        if name == "debt_relief":
            continue
        variable = person.entity.get_variable(name, check_existence=True)
        if variable.definition_period == YEAR:
            income_periods = [prior_year]
        else:
            income_periods = prior_year.get_subperiods(variable.definition_period)
        if any(
            has_input_for_period(simulation, name, income_period)
            for income_period in income_periods
        ):
            return True
    return False


def eceap_income_and_basis(person, period, parameters, uses_fpg):
    year = period.this_year
    spm_unit = person.spm_unit
    prior_year = year.offset(-1, YEAR)
    # PAO-45(1) permits either the prior calendar year or the 12 months before
    # application. With no detected prior-year inputs in the simulation, use
    # the application year's reported annual income as a proxy for the lookback.
    income_year = (
        prior_year if eceap_has_prior_income(person, prior_year, parameters) else year
    )
    reported_cents = spm_unit("wa_eceap_application_family_income_cents", period)
    # Verification applies to this application only. Core otherwise carries
    # even a verified zero forward to months without an application entry.
    if has_input_for_period(
        person.simulation, "wa_eceap_applicant_income_cents", period
    ):
        applicant_cents = person("wa_eceap_applicant_income_cents", period)
        reported_cents = where(
            applicant_cents != UNREPORTED_INCOME, applicant_cents, reported_cents
        )
    has_exact_income = reported_cents != UNREPORTED_INCOME
    annual = spm_unit("wa_eceap_family_income", income_year)
    supplied = has_input_for_period(
        person.simulation, "wa_eceap_family_income", income_year
    )
    verified = supplied & (annual >= 0)
    if income_year == year and has_input_for_period(
        person.simulation, "wa_eceap_family_income", prior_year
    ):
        # A prior total alone must not switch other families to an empty year.
        prior_total = spm_unit("wa_eceap_family_income", prior_year)
        annual = where(prior_total >= 0, prior_total, annual)
        verified |= prior_total >= 0
    income = where(has_exact_income, reported_cents / 100, annual)

    p = parameters(period).gov.states.wa.dcyf.eceap
    policy = p.income
    spm_size = spm_unit("spm_unit_size", year)
    size = spm_size
    unrelated = related_foster = family_of_one = np.zeros(person.count, dtype=bool)
    unrelated_children = 0
    if policy.foster_child_family_of_one:
        care = person("wa_eceap_care_arrangement", period)
        unspecified_care = care == WAECEAPCareArrangement.UNSPECIFIED
        legacy_kinship = unspecified_care & person("wa_eceap_kinship_care", year)
        unrelated_foster = (care == WAECEAPCareArrangement.UNRELATED_FOSTER_CARE) | (
            unspecified_care & ~legacy_kinship & person("is_in_foster_care", period)
        )
        unrelated_kinship = care == WAECEAPCareArrangement.UNRELATED_KINSHIP_CARE
        unrelated = unrelated_foster | unrelated_kinship
        related_foster = care == WAECEAPCareArrangement.RELATED_FOSTER_CARE
        family_of_one = (
            unrelated
            | related_foster
            | (care == WAECEAPCareArrangement.KINSHIP_CARE)
            | legacy_kinship
            | (care == WAECEAPCareArrangement.ADOPTED_FROM_CARE)
        )
        unrelated_children = spm_unit.sum(unrelated)
        # PAO-43 and PAO-44(1): income belonging to an unrelated placement
        # is outside the ordinary family assessment.
        size = where(family_of_one, 1, max_(1, spm_size - unrelated_children))

    entered = person("wa_eceap_applicant_family_size", year)
    size = where(~family_of_one & (entered > 0), entered, size)

    needs_adjusted_income = (
        ((unrelated_children > 0) | (income_year != year) | supplied)
        & ~family_of_one
        & ~has_exact_income
        & ~verified
    )
    if needs_adjusted_income.any():
        income = where(
            needs_adjusted_income,
            eceap_countable_family_income(
                spm_unit,
                person,
                income_year,
                parameters,
                unrelated,
            ),
            income,
        )

    named, amount, linked_size = named_parent_income(
        person,
        income_year,
        year,
        parameters,
        unrelated,
        related_foster,
    )
    size = where(named & ~family_of_one & (entered <= 0), linked_size, size)
    use_named = named & ~has_exact_income & (~verified | (income_year != year))
    income = where(use_named, amount, income)

    if policy.foster_child_family_of_one:
        # PAO-44 exceptions supersede even a verified family amount.
        grant = (
            person("wa_eceap_care_grant_cents", period) / 100
            if policy.count_care_grant
            else 0
        )
        income = where(family_of_one, grant, income)
        has_exact_income = has_exact_income | family_of_one

        # PAO-44(2)(b): for an unspecified monthly arrangement and a reported
        # kinship flag, calculate the child's applicable payments. The
        # application month selects the sources. Do not use child-specific
        # income before the family-of-one size rule applies.
        if legacy_kinship.any():
            sources = p.kinship_care_income_sources
            kinship_income = add(person, income_year, sources) if len(sources) else 0
            income = where(legacy_kinship, kinship_income, income)
            has_exact_income &= ~legacy_kinship

    if uses_fpg:
        state_group = person.household("state_group_str", year)
        basis = where(
            size == spm_size,
            spm_unit("spm_unit_fpg", year),
            fpg(size, state_group, year, parameters),
        )
    else:
        state = person.household("state_code_str", year)
        basis = smi(size, state, period, parameters)
    return income, basis.astype(np.float64), has_exact_income


def eceap_income_at_or_below(income, threshold, has_exact_income):
    income = np.round(income, 2)
    limit = np.round(threshold, 2)
    # The annual family-income variable uses float32. Compare at the same
    # representable precision for those values. Verified cents and care grants
    # retain their precision when two adjacent cents share a float32 value.
    return where(
        has_exact_income,
        income <= limit,
        income.astype(np.float32) <= limit.astype(np.float32),
    )


class wa_eceap_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income-eligible for Washington ECEAP under the standard pathway"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "After family-of-one rules, use verified applicant cents, shared "
        "application cents, then a verified annual total when prior-year "
        "income is not itemized. Otherwise use the named parents' income. "
        "Without ECEAP IDs the family is assessed together, even with a "
        "reported size or unrelated placement. Enter wa_eceap_applicant_family_size to "
        "supply the PAO-43 count independently of parent IDs. "
        "Monthly application income test. Use a verified lookback income if "
        "provided, otherwise read the previous calendar year when historical "
        "inputs exist in the simulation. With one year of data, the application "
        "year's income proxies for the lookback. For a prior-year lookback, "
        "children's Social Security is identified by is_child in the income "
        "year, so supply income-year ages or is_child; absent an is_child "
        "input, an omitted age defaults to 40. "
        "Report verified income for families with incomplete prior-year "
        "records. Apply the care arrangement in the application month. "
        "Verified income and care grants use exact cents, while calculated "
        "annual income uses float32 precision."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        # PDF pages 5-6 and 8.
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=5",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/State-Median-Income-Chart.pdf#page=1",
        # PDF pages 48-49.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        income, basis, has_exact_income = eceap_income_and_basis(
            person, period, parameters, p.uses_fpg
        )
        if p.uses_fpg:
            # 130% FPL ceiling (not 110%): families below 110% FPL have priority
            # for enrollment under RCW 43.216.505, while families between 110%
            # and 130% FPL are allowed for enrollment if space is available
            # under RCW 43.216.512 (no risk factor required). PolicyEngine does
            # not simulate space allocation, so both pathways are treated as
            # eligible. The 130-200% FPL with-risk-factor band is handled in
            # wa_eceap_risk_factor_eligible.
            # Candidate: us-wa:eceap-2024-25-income-basis
            threshold = basis * p.income.fpg_rate
        else:
            threshold = basis * p.income.smi_rate
        return eceap_income_at_or_below(income, threshold, has_exact_income)
