from policyengine_us.model_api import *


class az_529_college_savings_plan_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona 529 college savings plan subtraction"
    unit = USD
    reference = (
        # A.R.S. 43-1022(19)
        "https://www.azleg.gov/ars/43/01022.htm",
        # 2025 Form 140 instructions, line 34 (box 34a)
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140i.pdf#page=16",
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2022_140i.pdf#page=15",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.subtractions.college_savings

        filing_status = tax_unit("az_filing_status", period)
        contributions_529 = tax_unit("investment_in_529_plan", period)

        cap_per_beneficiary = p.cap[filing_status]
        beneficiaries = add(tax_unit, period, ["count_529_contribution_beneficiaries"])
        capped = min_(contributions_529, cap_per_beneficiary * beneficiaries)

        # A.R.S. 43-1022(19): "In the case of a husband and wife who file
        # separate returns, the subtraction may be taken by either taxpayer
        # or may be divided between them, but the total subtractions allowed
        # both husband and wife may not exceed $4,000 per beneficiary." Each
        # return keeps the full separate amount per beneficiary, since either
        # spouse may take the whole subtraction. A spouse filing separately
        # heads another tax unit; reach them through the marital unit only
        # when it holds exactly two people who each head a separate return:
        # without explicit marital units, everyone shares one default unit.
        separate = filing_status == filing_status.possible_values.SEPARATE
        person = tax_unit.members
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        couple = (person.marital_unit.nb_persons() == 2) & (
            person.marital_unit.sum(separate_head) == 2
        )
        own_capped = separate_head * tax_unit.project(capped)
        combined = person.marital_unit.sum(own_capped)
        # Each spouse reports the beneficiaries of their own contributions.
        # The shared limit covers beneficiaries both spouses fund, so the
        # couple's beneficiaries are the larger of the two counts.
        shared_beneficiaries = person.marital_unit.max(
            separate_head * tax_unit.project(beneficiaries)
        )
        combined_cap = tax_unit.project(cap_per_beneficiary) * shared_beneficiaries
        # Above the shared limit, divide it in proportion to the amount each
        # spouse could subtract on their own return.
        share = np.divide(
            own_capped,
            combined,
            out=np.zeros_like(own_capped),
            where=combined > 0,
        )
        prorated = separate_head & couple & (combined > combined_cap)
        return where(
            tax_unit.any(prorated),
            tax_unit.sum(where(prorated, share * combined_cap, 0)),
            capped,
        )
