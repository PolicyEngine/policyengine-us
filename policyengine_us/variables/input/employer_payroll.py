from policyengine_us.model_api import *

# A finite sentinel keeps omitted wages distinct from zero or negative wages.
MISSING_PAYROLL_WAGES = -1e30

_PAYROLL_OVERRIDE_NAMES = {
    name: f"_{name}_override"
    for name in (
        "ma_paid_leave_2019_q4_wages",
        "employer_total_ma_paid_leave_taxable_wages",
        "ny_paid_family_leave_weekly_capped_wages",
        "or_employee_statewide_transit_tax_rate",
        "or_statewide_transit_taxable_wages",
        "vt_child_care_contribution_wages",
        "employer_total_vt_child_care_contribution_wages",
    )
}


def route_payroll_overrides(situation):
    # Core fills the rest of a person input array with one static default.
    # Store those inputs separately so the public formula can resolve each
    # worker's missing value while preserving a reported zero.
    people = situation.get("people", {})
    if isinstance(people, dict):
        for person in people.values():
            if isinstance(person, dict):
                for name in person.keys() & _PAYROLL_OVERRIDE_NAMES.keys():
                    person[_PAYROLL_OVERRIDE_NAMES[name]] = person.pop(name)
    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        routed_axes = []
        for parallel in axes:
            group = []
            for axis in parallel:
                name = axis["name"]
                group.append({**axis, "name": _PAYROLL_OVERRIDE_NAMES.get(name, name)})
            routed_axes.append(group)
        situation["axes"] = routed_axes


def payroll_value(person, period, name, estimate):
    supplied = person(_PAYROLL_OVERRIDE_NAMES[name], period)
    return where(supplied == MISSING_PAYROLL_WAGES, estimate, supplied)


def missing_payroll_override(person, period, parameters):
    # An override in one year must never carry forward to another.
    return MISSING_PAYROLL_WAGES


class _ma_paid_leave_2019_q4_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Massachusetts PFML wages for the fourth quarter of 2019"
    definition_period = YEAR
    unit = USD
    end = "2019-12-31"
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _employer_total_ma_paid_leave_taxable_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Massachusetts employer PFML taxable wages"
    definition_period = YEAR
    unit = USD
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _ny_paid_family_leave_weekly_capped_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported New York PFL wages after the 2018 weekly cap"
    definition_period = YEAR
    unit = USD
    end = "2018-12-31"
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _or_employee_statewide_transit_tax_rate_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Oregon statewide transit tax rate"
    definition_period = YEAR
    unit = "/1"
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _or_statewide_transit_taxable_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Oregon statewide transit taxable wages"
    definition_period = YEAR
    unit = USD
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _vt_child_care_contribution_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Vermont Child Care Contribution wages"
    definition_period = YEAR
    unit = USD
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class _employer_total_vt_child_care_contribution_wages_override(Variable):
    value_type = float
    entity = Person
    label = "Reported Vermont employer Child Care Contribution wages"
    definition_period = YEAR
    unit = USD
    default_value = MISSING_PAYROLL_WAGES
    formula = missing_payroll_override


class employer_state_unemployment_tax_rate_override(Variable):
    value_type = float
    entity = Person
    label = "Employer state unemployment tax rate override"
    documentation = (
        "Optional employer-specific override for the employer-side state "
        "unemployment tax rate. Set to a non-negative rate to replace the "
        "model default."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = -1


class employer_headcount(Variable):
    value_type = int
    entity = Person
    label = "Employer headcount"
    documentation = (
        "Employer employee count used as a proxy for size-based payroll "
        "contribution rules, including paid leave and similar programs. For "
        "Minnesota Paid Leave's small employer rate it stands in for the "
        "employer's highest quarterly employee count in the basis period "
        "(Minn. Stat. 268B.14, subd. 5b)."
    )
    definition_period = YEAR
    default_value = 100


class employer_state_payroll_premium_deduction_share(Variable):
    value_type = float
    entity = Person
    label = "Employer state payroll premium deduction share"
    documentation = (
        "Share of the largest employee premium the law lets the employer "
        "deduct from wages that the employer actually deducts, for state "
        "programs where the law caps the deduction and leaves the amount to "
        "the employer: Colorado and Maryland FAMLI, Delaware Paid Leave, "
        "Hawaii TDI, Maine and Massachusetts Paid Family and Medical Leave, "
        "Minnesota Paid Leave, New York Paid Family Leave and Disability "
        "Benefits, the Vermont Child Care Contribution and Washington Paid "
        "Family and "
        "Medical Leave. 1, the default, deducts the full permitted share; 0 "
        "deducts nothing. Hawaii permits the lesser of half the cost of "
        "coverage and 0.5% of wages. The model holds no cost and uses 0.5%, "
        "so there a share of 1 gives an upper bound. Outside Hawaii and New "
        "York, whose employer cost is not modeled, the employer-side "
        "variables carry any part the employer does not deduct. For the "
        "state paid family and medical leave funds, federal law treats an "
        "employer's payment of the employee share as the employee's wages "
        "(Rev. Rul. 2025-4; Notice 2026-6). The model applies this to "
        "Maryland FAMLI only. Values outside 0 to 1 are treated as the "
        "nearer bound."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = 1


class employer_quarterly_payroll_expense_override(Variable):
    value_type = float
    entity = Person
    label = "Employer quarterly payroll expense override"
    documentation = (
        "Optional override for employer quarterly payroll expense used by "
        "payroll-expense taxes such as New York's MCTMT. Set to a non-negative "
        "amount to replace the model proxy."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # A single cent can change the MCTMT threshold or rate bracket.
        self.dtype = np.float64


class employer_total_payroll_tax_gross_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total payroll tax gross wages"
    documentation = (
        "Aggregate employer payroll-tax wages for employer-only payroll tax "
        "calculations. For a Maryland employer, include any FAMLI employee "
        "contributions it pays for its employees, as "
        "payroll_tax_gross_wages does for each worker: they are federal "
        "wages (Rev. Rul. 2025-4), and employer_total_cost_of_employment "
        "counts them from here."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_taxable_earnings_for_social_security(Variable):
    value_type = float
    entity = Person
    label = "Employer total taxable earnings for Social Security"
    documentation = (
        "Aggregate employer taxable earnings under the Social Security wage "
        "base for employer-only payroll tax calculations. For a Maryland "
        "employer, include any FAMLI employee contributions it pays for "
        "employees below that wage base."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_taxable_earnings_for_federal_unemployment_tax(Variable):
    value_type = float
    entity = Person
    label = "Employer total taxable earnings for federal unemployment tax"
    documentation = (
        "Aggregate employer taxable earnings for FUTA in employer-only "
        "payroll tax calculations."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_taxable_earnings_for_state_unemployment_tax(Variable):
    value_type = float
    entity = Person
    label = "Employer total taxable earnings for state unemployment tax"
    documentation = (
        "Aggregate employer taxable earnings for state unemployment taxes and "
        "related employer taxes that share that base."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_ny_mctmt_zone_1_quarterly_payroll_expense(Variable):
    value_type = float
    entity = Person
    label = "Employer quarterly MCTMT payroll expense in New York Zone 1"
    documentation = (
        "Aggregate employer quarterly payroll expense in New York MCTMT Zone 1 "
        "for employer-only payroll tax calculations."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before combining the two zones' payroll.
        self.dtype = np.float64


class employer_ny_mctmt_zone_2_quarterly_payroll_expense(Variable):
    value_type = float
    entity = Person
    label = "Employer quarterly MCTMT payroll expense in New York Zone 2"
    documentation = (
        "Aggregate employer quarterly payroll expense in New York MCTMT Zone 2 "
        "for employer-only payroll tax calculations."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before combining the two zones' payroll.
        self.dtype = np.float64


class employer_total_co_denver_occupational_privilege_tax_employee_months(Variable):
    value_type = int
    entity = Person
    label = "Employer Denver occupational privilege taxable employee-months"
    documentation = (
        "Annual count of taxable employee-months for Denver's business "
        "occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_denver_occupational_privilege_tax_owner_months(Variable):
    value_type = int
    entity = Person
    label = "Employer Denver occupational privilege owner-months"
    documentation = (
        "Annual count of owner, partner, or manager months subject to "
        "Denver's business occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_glendale_occupational_privilege_tax_employee_months(Variable):
    value_type = int
    entity = Person
    label = "Employer Glendale occupational privilege taxable employee-months"
    documentation = (
        "Annual count of taxable employee-months for Glendale's employer "
        "occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_glendale_occupational_privilege_tax_owner_months(Variable):
    value_type = int
    entity = Person
    label = "Employer Glendale occupational privilege owner-months"
    documentation = (
        "Annual count of owner, partner, officer, or self-employed months "
        "subject to Glendale's employer occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_greenwood_village_occupational_privilege_tax_employee_months(
    Variable
):
    value_type = int
    entity = Person
    label = "Employer Greenwood Village occupational privilege taxable employee-months"
    documentation = (
        "Annual count of taxable employee-months for Greenwood Village's "
        "employer occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_greenwood_village_occupational_privilege_tax_owner_months(
    Variable
):
    value_type = int
    entity = Person
    label = "Employer Greenwood Village occupational privilege owner-months"
    documentation = (
        "Annual count of owner, partner, or officer months subject only to "
        "Greenwood Village's employer occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_co_sheridan_occupational_privilege_tax_employee_months(Variable):
    value_type = int
    entity = Person
    label = "Employer Sheridan occupational privilege taxable employee-months"
    documentation = (
        "Annual count of taxable employee-months for Sheridan's employer "
        "occupational privilege tax."
    )
    definition_period = YEAR
    default_value = 0


class employer_total_mo_st_louis_payroll_expense(Variable):
    value_type = float
    entity = Person
    label = "Employer St. Louis payroll expense"
    documentation = (
        "Aggregate compensation subject to the St. Louis payroll expense tax."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_or_trimet_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer TriMet taxable wages"
    documentation = (
        "Aggregate wages for services performed within the TriMet district "
        "that are subject to the transit payroll tax."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_or_lane_transit_district_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer Lane Transit District taxable wages"
    documentation = (
        "Aggregate wages for services performed within the Lane Transit "
        "District that are subject to the transit payroll tax."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_wa_seattle_social_housing_excess_compensation(Variable):
    value_type = float
    entity = Person
    label = "Employer Seattle social housing excess compensation"
    documentation = (
        "Aggregate Seattle compensation above the Social Housing Tax's "
        "employee-level threshold."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_wa_seattle_payroll_expense_prior_year_total(Variable):
    value_type = float
    entity = Person
    label = "Employer Seattle payroll expense prior-year total payroll"
    documentation = (
        "Aggregate prior-year Seattle payroll expense used to determine "
        "whether the Seattle payroll expense tax applies."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_wa_seattle_payroll_expense_current_year_total(Variable):
    value_type = float
    entity = Person
    label = "Employer Seattle payroll expense current-year total payroll"
    documentation = (
        "Aggregate current-year Seattle payroll expense used to determine "
        "the Seattle payroll expense tax rate schedule."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll(Variable):
    value_type = float
    entity = Person
    label = "Employer Seattle payroll expense lower-band taxable payroll"
    documentation = (
        "Aggregate Seattle payroll expense subject to the lower taxable "
        "compensation band of the Seattle payroll expense tax."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0


class employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll(Variable):
    value_type = float
    entity = Person
    label = "Employer Seattle payroll expense upper-band taxable payroll"
    documentation = (
        "Aggregate Seattle payroll expense subject to the upper taxable "
        "compensation band of the Seattle payroll expense tax."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
