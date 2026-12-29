from policyengine_us.model_api import *


class alimony_agreement_adopts_repeal(Variable):
    value_type = bool
    entity = Person
    label = "Alimony agreement modified to adopt the repeal"
    definition_period = YEAR
    default_value = False
    documentation = (
        "The pre-2019 divorce or separation agreement was modified after "
        "2018 to expressly apply the repeal of the alimony deduction and "
        "income inclusion. Set this for years the modification applies. "
        "Enter any express New York election separately."
    )
    reference = (
        # Pub. L. 115-97, section 11051(c)(2).
        "https://www.law.cornell.edu/uscode/text/26/215",
        "https://www.irs.gov/taxtopics/tc452",
    )


class ny_alimony_agreement_adopts_section_612_w(Variable):
    value_type = bool
    entity = Person
    label = "Alimony agreement modified to adopt New York Tax Law § 612(w)"
    definition_period = YEAR
    default_value = False
    documentation = (
        "The post-2018 modification of a pre-2019 agreement expressly "
        "applies New York Tax Law § 612(w). Set this for each year it "
        "applies, in addition to the federal repeal election."
    )
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/612",
        # New York IT-225 instructions, codes A-119 and S-136.
        "https://www.tax.ny.gov/pdf/2024/inc/it225i_2024.pdf",
    )


def alimony_under_old_rules(person, period, parameters):
    p = parameters(period).gov.irs.ald.alimony_expense
    before_cutoff = p.divorce_year_threshold.calc(person("divorce_year", period))
    # Section 11051(c)(2) applies only to modifications after 2018.
    if period.start.year < 2019:
        return before_cutoff
    return before_cutoff * ~person("alimony_agreement_adopts_repeal", period)
