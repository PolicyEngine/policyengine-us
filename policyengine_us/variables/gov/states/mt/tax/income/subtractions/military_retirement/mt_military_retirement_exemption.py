from policyengine_us.model_api import *


def tax_year_input(population, name, period):
    # Read the input even when absent so a later branch update invalidates
    # results calculated from the default.
    entered = population(name, period)
    simulation = population.simulation
    holder = simulation.get_holder(name)
    if period in holder.get_input_periods(simulation.branch_name):
        return entered
    return holder.variable.default_value


class mt_military_retirement_exemption(Variable):
    value_type = float
    entity = Person
    label = "Montana working military retirement and survivor benefit exemption"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The tax unit head carries the return's Form WMRE exemption. "
        "The automatic estimate uses annual income and assumes full-year "
        "Montana residency and that the taxable military payments are from "
        "armed forces, National Guard or reserve service. Enter qualifying "
        "pay and survivor benefits separately for mixed service or payments "
        "received during part-year residency or when only one stream meets the "
        "residency criteria. The retirement exemption is "
        "limited by Montana source wage income. The year-specific tax unit "
        "override replaces the estimate from the filers' income sources."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3",
        "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/ad7e9270-84be-418c-b856-f0fd2d4cdf3d/document/ee199d7f-bc90-4ecb-8520-65350d960926",
        # PDF pages 1, 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions.military_retirement
        tax_unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period)
        year = period.start.year
        first_year = person("mt_military_retirement_exemption_first_year", period)
        within_window = (first_year == 0) | (
            (year >= first_year) & (year < first_year + p.eligibility_years)
        )
        nonresident_year = person(
            "mt_military_retirement_exemption_nonresident_year_after_claim", period
        )
        before_disqualification = (nonresident_year == 0) | (year < nonresident_year)
        eligible = (
            filer
            & within_window
            & before_disqualification
            & tax_year_input(
                person, "mt_military_retirement_exemption_eligible", period
            )
        )

        pay = person("military_retirement_pay", period)
        survivor = person("military_retirement_pay_survivors", period)
        # Federal gross income floors the combined military income for each
        # person. Apply any negative adjustment before the Montana limits.
        retirement_pay = max_(0, pay + min_(0, survivor))
        survivor_benefits = max_(0, survivor + min_(0, pay))
        qualifying_pay = tax_year_input(
            person, "mt_military_retirement_qualifying_pay", period
        )
        qualifying_survivor = tax_year_input(
            person, "mt_military_retirement_qualifying_survivor_benefits", period
        )
        retirement_pay = where(
            qualifying_pay >= 0, min_(qualifying_pay, retirement_pay), retirement_pay
        )
        survivor_benefits = where(
            qualifying_survivor >= 0,
            min_(qualifying_survivor, survivor_benefits),
            survivor_benefits,
        )

        # Form WMRE Part II floors each return-level income source at zero.
        earned_income = 0
        for source in p.earned_income_sources:
            income = person(source, period)
            if source == "irs_employment_income":
                income = income + person("taxable_dependent_care_benefits", period)
                montana_wages = tax_year_input(
                    person, "mt_military_retirement_montana_wages", period
                )
                income = where(montana_wages >= 0, montana_wages, income)
            elif source == "total_self_employment_income":
                income = income - tax_year_input(
                    person, "mt_military_retirement_passive_schedule_c_income", period
                )
            elif (
                source == "mt_military_retirement_nonpassive_partnership_s_corp_income"
            ):
                income = income + tax_year_input(
                    person,
                    "mt_military_retirement_active_montana_rental_income",
                    period,
                )
            earned_income = earned_income + max_(0, tax_unit.sum(filer * income))

        entered = tax_year_input(
            tax_unit,
            "mt_military_retirement_montana_source_wage_income_override",
            period,
        )
        wage_income = where(entered >= 0, entered, earned_income)
        retirement_exemption = min_(
            p.rate * tax_unit.sum(eligible * retirement_pay), wage_income
        )
        # MCA 15-30-2120(3)(n)(ii) does not cap survivor benefits by wages.
        survivor_exemption = p.survivor_rate * tax_unit.sum(
            eligible * survivor_benefits
        )
        is_head = person("is_tax_unit_head", period)
        return p.in_effect * is_head * (retirement_exemption + survivor_exemption)
