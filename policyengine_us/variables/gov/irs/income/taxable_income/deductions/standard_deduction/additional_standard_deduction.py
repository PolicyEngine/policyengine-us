from policyengine_us.model_api import *


class additional_standard_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Additional standard deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s63/#f",
        "https://uscode.house.gov/us/usc/t26/s151/#b",
        "https://www.irs.gov/publications/p501",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.standard.aged_or_blind
        filing_status = tax_unit("filing_status", period)
        count = tax_unit("aged_blind_count", period)
        # 26 U.S.C. 63(f)(1)(B) and (2)(B) add the spouse's amounts on a return
        # that isn't joint if 151(b) allows an exemption for the spouse. The
        # entry carries the facts of 151(b). Publication 501, Table 7, opens the
        # spouse's boxes to married people filing separately only.
        spouse_boxes_allowed = (
            filing_status == filing_status.possible_values.SEPARATE
        ) & tax_unit("separate_filer_spouse_exemption_eligible", period)
        if np.any(spouse_boxes_allowed):
            person = tax_unit.members
            boxes = (person("age", period) >= p.age_threshold).astype(int) + person(
                "is_blind", period
            ).astype(int)
            # The spouse is the other person of a marital unit of two, is on
            # another return and has no gross income (151(b)). A spouse on this
            # return is in aged_blind_count.
            tax_unit_id = tax_unit.members_entity_id
            couple = person.marital_unit
            has_income = person("irs_gross_income", period) > 0
            spouse_elsewhere = (
                (couple.nb_persons() == 2)
                & (couple.max(tax_unit_id) != couple.min(tax_unit_id))
                & (couple.sum(has_income) == has_income)
            )
            spouse_boxes = where(spouse_elsewhere, couple.sum(boxes) - boxes, 0)
            head = person("is_tax_unit_head", period)
            count = count + spouse_boxes_allowed * tax_unit.sum(head * spouse_boxes)
        return p.amount[filing_status] * count
