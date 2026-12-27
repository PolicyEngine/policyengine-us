from policyengine_us.model_api import *


class wa_pte_combined_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = (
        "Washington Senior/Disabled Property Tax Exemption combined disposable income"
    )
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-120",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income
        # RCW 84.36.383(2), (7) and WAC 458-16A-120(2) count the
        # claimant, spouse/domestic partner and occupying cotenants.
        # Use non-dependent tax-unit members as the claimant/spouse proxy
        # for person-level sources; cotenant income is reported separately.
        person = tax_unit.members
        not_dependent = ~person("is_tax_unit_dependent", period)
        own_income = 0
        for source in p.sources:
            if tax_unit.entity.get_variable(source).entity.is_person:
                own_income += tax_unit.sum(
                    where(not_dependent, person(source, period), 0)
                )
            else:
                own_income += add(tax_unit, period, [source])
        cotenant_income = tax_unit("wa_pte_cotenant_disposable_income", period)
        income = own_income + cotenant_income
        # RCW 84.36.383(2) limits deductions to claimant/spouse payments.
        itemized = tax_unit.sum(
            where(not_dependent, add(person, period, p.deductions.sources), 0)
        )
        # ESSB 6162 (RCW 84.36.383(14)) lets the claimant elect the standard
        # deduction in place of the itemized medical basket. The per-claimant
        # amount applies once, plus an additional amount if filing jointly
        # (proxying spouse or domestic partner cohabitation).
        is_joint = tax_unit("tax_unit_is_joint", period)
        standard = p.deductions.standard_amount * (1 + is_joint)
        return income - max_(itemized, standard)
