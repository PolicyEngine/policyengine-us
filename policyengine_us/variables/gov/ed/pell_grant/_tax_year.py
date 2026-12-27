from policyengine_us.model_api import np, where


def uses_earlier_year(population, period):
    """Whether the award uses the entered second preceding tax year.

    Awards before the Student Aid Index applies never do.
    """
    system = population.simulation.tax_benefit_system
    if not system.get_parameters_at_instant(period.start).gov.ed.pell_grant.uses_sai:
        return np.zeros(population.count, dtype=bool)
    tax_unit = population.tax_unit if population.entity.is_person else population
    return tax_unit("pell_grant_uses_second_preceding_tax_year", period)


def from_income_year(population, period, amount):
    """Select tax data per tax unit, skipping the earlier year by default."""
    current = amount(period)
    flag = uses_earlier_year(population, period)
    if not np.any(flag):
        return current
    return where(flag, amount(period.offset(-2, "year")), current)


def in_whole_dollars(population, period):
    """Whether the award's worksheet is in whole dollars, with the Tax Table."""
    tax_unit = population.tax_unit if population.entity.is_person else population
    return tax_unit("pell_grant_worksheet_in_whole_dollars", period)


def whole_dollars(amount):
    """Round to three decimals, then to whole dollars, halves away from zero."""
    amount = np.round(np.asarray(amount, dtype=float), 3)
    return np.sign(amount) * np.floor(np.abs(amount) + 0.5)


def worksheet_step(population, period, amount):
    """Round a step of the Student Aid Index worksheets to whole dollars.

    The guide rounds "the intermediate value that is the result of each step"
    (2024-25 FAFSA Pell Eligibility and SAI Guide, page 5). Without the second
    preceding tax year, the award year's data stand in for the return that the
    worksheets read, and the amounts keep their cents. They also keep them when
    no entry shows the return's row in the Tax Table
    (pell_grant_worksheet_in_whole_dollars).
    """
    flag = in_whole_dollars(population, period)
    if not np.any(flag):
        return amount
    return where(flag, whole_dollars(amount).astype(amount.dtype), amount)
