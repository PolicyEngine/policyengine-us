from policyengine_us.model_api import np, where


def from_income_year(population, period, amount):
    """Select tax data per tax unit, skipping the earlier year by default."""
    current = amount(period)
    tax_unit = population.tax_unit if population.entity.is_person else population
    flag = tax_unit("pell_grant_uses_second_preceding_tax_year", period)
    if not np.any(flag):
        return current
    return where(flag, amount(period.offset(-2, "year")), current)
