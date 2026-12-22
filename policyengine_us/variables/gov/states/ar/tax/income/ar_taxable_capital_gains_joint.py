from policyengine_us.model_api import *


class ar_taxable_capital_gains_joint(Variable):
    value_type = float
    entity = Person
    label = "Arkansas taxable capital gains when married filing jointly"
    unit = USD
    reference = (
        "https://codes.findlaw.com/ar/title-26-taxation/ar-code-sect-26-51-815.html",
        "https://www.law.cornell.edu/cfr/text/26/1.6013-4",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000D_CapitalGains.pdf#page=1",
    )
    definition_period = YEAR
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.tax.income.gross_income.capital_gains
        filing_status = person.tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        has_spouse = person.tax_unit.any(person("is_tax_unit_spouse", period))
        # On an Arkansas joint return (Status 2), spouses combine capital gains
        # and losses with the $3,000 joint loss cap regardless of federal
        # filing status; a single-spouse SEPARATE unit (Status 5) keeps the
        # $1,500 separate cap.
        is_joint_return = (filing_status == statuses.JOINT) | (
            (filing_status == statuses.SEPARATE) & has_spouse
        )
        loss_cap = where(is_joint_return, p.loss_cap.JOINT, p.loss_cap[filing_status])

        def calc_taxable(lt_gains, st_gains):
            st_loss = max_(-st_gains, 0)
            net_cap_gain = lt_gains - st_loss
            capped_net_cap_gain = min_(net_cap_gain, p.exempt.cap)
            exempt_fraction = where(capped_net_cap_gain > 0, p.exempt.rate, 0)
            taxable_amount = capped_net_cap_gain * (1 - exempt_fraction)
            stcg_if_any = max_(st_gains, 0)
            return max_(-loss_cap, taxable_amount + stcg_if_any)

        lt_person = person("long_term_capital_gains", period) + max_(
            person("non_sch_d_capital_gains", period), 0
        )
        st_person = person("short_term_capital_gains", period)
        per_person = calc_taxable(lt_person, st_person)

        # Under A.C.A. § 26-51-815(a) and 26 CFR § 1.6013-4, spouses filing
        # jointly combine their capital gains and losses before applying the
        # 50% net capital gain exclusion and $3,000 loss cap.
        is_dependent = person("is_tax_unit_dependent", period)
        is_head = person("is_tax_unit_head", period)
        lt_joint = person.tax_unit.sum(where(is_dependent, 0, lt_person))
        st_joint = person.tax_unit.sum(where(is_dependent, 0, st_person))
        joint_total = calc_taxable(lt_joint, st_joint)
        joint_result = where(is_head, joint_total, 0)

        return where(is_joint_return, joint_result, per_person)
