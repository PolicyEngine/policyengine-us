from policyengine_us.model_api import *


class ks_unborn_child_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas unborn child exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0121.html",
        "https://www.ksrevenue.gov/taxnotices/notice25-07.pdf#page=1",
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=6",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.exemptions.unborn_child
        if not p.in_effect:
            return 0
        # K.S.A. 79-32,121(a)(4)(A): an additional exemption for each dependent
        # allowed under (a)(3) who was born in the tax year. The model has no
        # birth date, so a dependent under one at the end of the year stands in
        # for a child born during the year.
        person = tax_unit.members
        newborn_dependent = person("is_tax_unit_dependent", period) & (
            person("age", period) < 1
        )
        # A return that can be claimed elsewhere has no (a)(3) dependents (see
        # ks_dependent_exemptions), so it has no newborn exemption either.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        newborns = where(filer_is_dependent, 0, tax_unit.sum(newborn_dependent))
        # (a)(4)(B): a parent may claim an exemption for a stillbirth for the
        # tax year in which the certificate of stillbirth is issued.
        stillbirths = tax_unit("tax_unit_stillborn_children", period)
        return p.amount * (newborns + stillbirths)
