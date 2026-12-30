from policyengine_us.model_api import *


class oh_business_income_person(Variable):
    value_type = float
    entity = Person
    label = "Ohio business income for each filer"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5747.01",
        # 2024 Ohio IT 1040 instructions, Ohio Schedule of Business Income
        "https://dam.assets.ohio.gov/image/upload/tax.ohio.gov/forms/ohio_individual/individual/2024/it1040-booklet.pdf#page=26",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.tax.income.business_income
        # The schedule lists the business income "that you (and your spouse,
        # if filing jointly) received"; a dependent's income is on the
        # dependent's own return. Losses net against gains.
        not_dependent = ~person("is_tax_unit_dependent", period)
        if above_the_line(parameters, period, ["loss_ald"]):
            return not_dependent * add(person, period, p.sources)
        # R.C. 5747.01(A)(28) deducts from "the portion of an individual's
        # federal adjusted gross income that is business income". When a
        # reform repeals the loss deduction, federal AGI includes each
        # source's income with no loss taken off (irs_gross_income).
        income = 0
        for source in p.sources:
            income = income + max_(0, person(source, period))
        return not_dependent * income
