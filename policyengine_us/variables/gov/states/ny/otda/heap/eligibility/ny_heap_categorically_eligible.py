from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household


def _spouse_in_unit(person):
    """Whether a spouse shares the SPM unit, with each home looked at by itself.

    Marital units that one home enters keep the model from pairing two separate
    filers in another.
    """
    couples = couples_by_household(person.simulation)
    if couples is None:
        return np.zeros(person.count, dtype=bool)
    # A chart repeats the people in the same order.
    row = np.arange(person.count)
    place = row % len(couples[0])
    spouse = couples[0][place]
    unit = person.spm_unit.reference_entity.members_entity_id
    return (spouse >= 0) & (unit[row - place + spouse] == unit)


class ny_heap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "New York HEAP categorical income eligibility"
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-393.4",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-398-4.5",
        "https://liheapch.acf.gov/docs/2026/state-plans/NY_Plan_2026.pdf#page=5",
        # PDF pages 37, 110.
        "https://otda.ny.gov/programs/heap/HEAP-manual.pdf#page=37",
    )
    documentation = (
        "Receipt of SNAP, TANF or Code A SSI. 18 NYCRR 393.4(b), (c)(1)(iii) and the "
        "manual glossary define Code A as an SSI individual or couple living alone "
        "in the federal own-household arrangement, so the SPM unit may hold no one "
        "but the recipient or the recipient couple, foster members aside, unless "
        "a recipient counts as living alone under 18 NYCRR 398-4.5(a)(1). Two "
        "recipients count as a couple if they share a return or a marital unit, "
        "or if is_married, spm_unit_is_married, cohabitating_spouses on either "
        "return, either one's joint SSI claim or a filing_status of SEPARATE on "
        "both returns shows the marriage. "
        "Set ny_ssp_living_arrangement to LIVING_ALONE for a recipient who "
        "prepares most meals separately or has them prepared separately. Recurring "
        "receipt on the application date is approximated; expedited/emergency-only "
        "benefits and roomer-only awards cannot be distinguished. Chapter 8 D.10 "
        "also qualifies Safety Net Assistance, but no NY-specific receipt input "
        "identifies it."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        arrangement = person("ssi_federal_living_arrangement", period.first_month)
        own_household = arrangement == arrangement.possible_values.OWN_HOUSEHOLD
        # The manual (page 37) asks about SSI at application. January, inside the
        # winter season, stands in for that month, as for the living arrangement.
        # Annual receipt of SNAP or TANF stands in for January.
        receives_ssi = (person("ssi", period.first_month) > 0) | person(
            "receives_ssi", period.first_month
        )
        excluded = person("ny_heap_is_excluded_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        included = ~excluded
        people = spm_unit.sum(included)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        marital_unit = person.marital_unit.reference_entity.members_entity_id

        def in_one(unit):
            low = spm_unit.min(where(included, unit, np.inf))
            return low == spm_unit.max(where(included, unit, -1))

        # Two recipients who share neither a return nor a marital unit are a
        # couple if an entry shows the marriage. One person's entry is enough,
        # as the home holds nobody else. The marriage of the family and of the
        # SPM unit is true by itself if a return has a spouse on it.
        family_id = person.family.reference_entity.members_entity_id
        role = person("is_tax_unit_spouse", period)
        family_married = person.family("is_married", period) & ~person.family.any(role)
        home_married = spm_unit("spm_unit_is_married", period) & ~spm_unit.any(role)
        cohabiting = person.tax_unit("cohabitating_spouses", period)
        # Another home's entry for January makes the first one false here.
        joint_claim = person(
            "ssi_couple_computation_applies", period.first_month
        ) | person("ssi_claim_is_joint", period)
        married = (
            home_married
            | (in_one(family_id) & spm_unit.all(excluded | family_married))
            | spm_unit.any(included & (cohabiting | joint_claim))
            | spm_unit.all(excluded | _spouse_in_unit(person))
        )
        couple = (people == 2) & (in_one(tax_unit) | in_one(marital_unit) | married)
        # 18 NYCRR 398-4.5(a)(1): somebody who lives with others but, for
        # example, prepares meals separately counts as living alone.
        state = person("ny_ssp_living_arrangement", period.first_month)
        state_alone = included & (state == state.possible_values.LIVING_ALONE)
        living_alone = spm_unit.all(excluded | (receives_ssi & head_or_spouse)) & (
            (people <= 1) | couple | spm_unit.any(state_alone)
        )
        qualifying_ssi = living_alone & spm_unit.any(
            receives_ssi
            & own_household
            & person("is_citizen_or_legal_immigrant", period)
            & ~excluded
        )
        return (add(spm_unit, period, ["snap", "tanf"]) > 0) | qualifying_ssi
