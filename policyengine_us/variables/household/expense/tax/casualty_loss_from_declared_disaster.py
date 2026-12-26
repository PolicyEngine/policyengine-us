from policyengine_us.model_api import *


class casualty_loss_from_declared_disaster(Variable):
    value_type = float
    entity = Person
    label = "Casualty loss from a federally declared disaster"
    documentation = (
        "The part of casualty_loss attributable to a federally declared disaster."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    # 26 U.S.C. § 165(h)(5)
    reference = (
        "https://www.govinfo.gov/link/uscode/26/165?type=usc&year=2024&link-type=html"
    )


def filer_disaster_losses(tax_unit, period):
    """Cap each filer's disaster loss before pooling losses on a joint return."""
    person = tax_unit.members
    loss = person("casualty_loss", period).astype(np.float64).round(2)
    disaster = (
        person("casualty_loss_from_declared_disaster", period)
        .astype(np.float64)
        .round(2)
    )
    eligible = max_(0, min_(loss, disaster))
    return tax_unit.sum(eligible * ~person("is_tax_unit_dependent", period))
