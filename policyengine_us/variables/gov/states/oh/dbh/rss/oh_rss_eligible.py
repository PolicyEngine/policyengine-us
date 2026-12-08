from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch, has_input


class oh_rss_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Ohio RSS categorical and placement requirements"
    definition_period = MONTH
    defined_for = StateCode.OH
    documentation = (
        "From August 2025, the ordinary route uses Medicaid eligibility. "
        "Enter a Medicaid eligibility determination as is_medicaid_eligible. "
        "An applicant who meets SSI's criteria other than income can also meet "
        "the Medicaid requirement through Ohio's state-supplement-only group."
    )
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20250801.pdf#page=2",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5122-36-02",
        # PDF pages 17-18
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/OH/OH-15-015.pdf#page=17",
    )

    def formula(person, period, parameters):
        medicaid = person(
            "medicaid_enrolled_for_ssi_state_supplement", period.this_year
        )
        return _meets_rss_requirements(person, period, parameters, medicaid)

    def formula_2025_08_01(person, period, parameters):
        medicaid_eligible = _medicaid_eligibility(person, period.this_year, parameters)
        return _meets_rss_requirements(person, period, parameters, medicaid_eligible)


def _medicaid_eligibility(person, year, parameters):
    simulation = person.simulation
    work_requirements = parameters(year).gov.hhs.medicaid.eligibility.work_requirements
    pass_through = "medicaid_community_engagement_pass_through_eligible"
    if (
        not work_requirements.applies
        or has_input(simulation, "is_medicaid_eligible", year)
        or has_input(simulation, pass_through, year.first_month)
    ):
        return person("is_medicaid_eligible", year)

    # Aged, blind or disabled applicants satisfy the work requirement without
    # the SNAP/TANF exclusion. SNAP counts RSS as income.
    branch_name = f"{simulation.branch_name}_oh_rss_medicaid_eligibility_{year}"
    try:
        branch = get_override_branch(
            simulation,
            branch_name,
            year,
            {pass_through: (year.first_month, np.zeros(person.count, dtype=bool))},
        )
        return branch.calculate("is_medicaid_eligible", year)
    finally:
        simulation.branches.pop(branch_name, None)


def _meets_rss_requirements(person, period, parameters, medicaid):
    p = parameters(period).gov.states.oh.dbh.rss
    # Ohio's Medicaid state plan covers adults in group living arrangements who
    # receive only a state supplement and meet SSI's criteria apart from income.
    state_supplement_only = person("is_ssi_eligible", period) & (
        person("uncapped_ssi", period) <= 0
    )
    return (
        person("oh_rss_certified", period)
        & (person("age", period.this_year) >= p.minimum_age)
        & person("is_ssi_aged_blind_disabled", period.this_year)
        & (medicaid | state_supplement_only)
    )
