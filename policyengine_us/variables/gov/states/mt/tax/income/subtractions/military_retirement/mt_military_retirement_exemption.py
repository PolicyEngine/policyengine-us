from policyengine_us.model_api import *


class mt_military_retirement_exemption(Variable):
    value_type = float
    entity = Person
    label = "Montana working military retirement and survivor benefit exemption"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The tax unit head carries the return's Form WMRE exemption. Enter "
        "resident receipts in mt_military_retirement_pay_while_resident and "
        "mt_military_survivor_benefits_while_resident. "
        "Set military_retirement_pay_is_armed_forces or "
        "military_retirement_pay_survivors_is_armed_forces to false for NOAA "
        "or Public Health Service payments. Use a negative "
        "mt_military_retirement_wage_income_adjustment for work outside "
        "Montana or passive income counted in earnings. Report departure "
        "after a claim in mt_military_retirement_exemption_nonresident_year. "
        "Set is_tax_unit_spouse to false for a dependent adult. Leave Form "
        "WMRE amounts out of mt_other_subtractions."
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

        # Armed forces, National Guard and reserve service qualify. NOAA and
        # Public Health Service payments do not.
        pay = person("armed_forces_retirement_pay", period)
        survivor = person("armed_forces_retirement_pay_survivors", period)
        # Federal gross income nets a negative entry in one payment against
        # the other, whatever the service, and only the federally taxed amount
        # qualifies.
        all_pay = person("military_retirement_pay", period)
        all_survivor = person("military_retirement_pay_survivors", period)
        taxable_pay = max_(0, pay + min_(0, all_survivor))
        resident_pay = person("mt_military_retirement_pay_while_resident", period)
        taxable_pay = where(
            resident_pay >= 0, min_(taxable_pay, resident_pay), taxable_pay
        )
        taxable_survivor = max_(0, survivor + min_(0, all_pay))
        resident_survivor = person(
            "mt_military_survivor_benefits_while_resident", period
        )
        taxable_survivor = where(
            resident_survivor >= 0,
            min_(taxable_survivor, resident_survivor),
            taxable_survivor,
        )
        eligible_pay = taxable_pay * person(
            "mt_military_retirement_exemption_eligible", period
        )
        eligible_survivor = taxable_survivor * person(
            "mt_military_survivor_exemption_eligible", period
        )

        # Montana source wage income, MCA 15-30-2120(8)(b).
        # Form WMRE line 2: Form 1040 line 1z, including taxable dependent
        # care benefits.
        wages = person("irs_employment_income", period) + person(
            "taxable_dependent_care_benefits", period
        )
        # Line 3: Schedule C.
        business = person("total_self_employment_income", period)
        # Line 4. ARM 42.15.1501(2) leaves out passive activities.
        partnership = person("partnership_s_corp_income", period) - person(
            "passive_partnership_s_corp_income", period
        )
        # Line 5: Schedule F.
        farm = person("farm_operations_income", period)
        # The form floors each line at zero, so a loss on one line does not
        # reduce another.
        form_income = sum(
            max_(0, tax_unit.sum(filer * income))
            for income in (wages, business, partnership, farm)
        )
        wage_income = max_(
            0,
            form_income
            + tax_unit("mt_military_retirement_wage_income_adjustment", period),
        )

        retirement_exemption = min_(
            p.rate * tax_unit.sum(filer * eligible_pay), wage_income
        )
        # MCA 15-30-2120(3)(n)(ii) does not limit survivor benefits by wages.
        survivor_exemption = p.survivor_rate * tax_unit.sum(filer * eligible_survivor)
        is_head = person("is_tax_unit_head", period)
        return p.in_effect * is_head * (retirement_exemption + survivor_exemption)
