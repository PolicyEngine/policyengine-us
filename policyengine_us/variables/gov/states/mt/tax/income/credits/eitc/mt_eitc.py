from policyengine_us.model_api import *


class mt_eitc(Variable):
    value_type = float
    entity = Person
    label = "Montana EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0180/0150-0300-0230-0180.html",
        # Laws of Montana 2017, chapter 381, sections 1 and 4.
        "https://docs.legmt.gov/download-ticket?ticketId=c64da15b-15fd-4015-9901-7aa12b3f6855#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        federal_eitc = person.tax_unit("eitc", period)
        p = parameters(period).gov.states.mt.tax.income.credits.eitc
        # Since the eitc amount can be attributed to either spouse, we will allocate the
        # value to the head
        is_head = person("is_tax_unit_head", period)
        earned_income = person.tax_unit("mt_eitc_earned_income", period)
        disallowed_income = tax_unit_non_dep_sum(
            "mt_eitc_section_501d_income", person.tax_unit, period
        )
        if period.start.year >= 2024:
            disallowed_income = disallowed_income + tax_unit_non_dep_sum(
                "mt_active_duty_pay_subtraction", person.tax_unit, period
            )
        reduction = np.divide(
            max_(disallowed_income, 0),
            earned_income,
            out=np.zeros_like(earned_income),
            where=earned_income > 0,
        )
        share = max_(1 - reduction, 0)
        if period.start.year >= 2024:
            # Worksheet A line 4 already excludes all nonqualifying earnings.
            entered = person.tax_unit("mt_eitc_montana_earned_income", period)
            share = np.divide(
                min_(entered, earned_income),
                earned_income,
                out=share,
                where=(entered >= 0) & (earned_income > 0),
            )
        state_eitc = federal_eitc * p.match * share
        # Separate filers are inleigible for the Montana EITC, this case is currently
        # excluded as we only model separate filing on the same return
        return is_head * state_eitc
