from policyengine_us.model_api import *


class social_security_retirement_data_year_age(Variable):
    value_type = float
    quantity_type = STOCK
    default_value = 0
    entity = Person
    definition_period = YEAR
    label = "Age in the data year of the stored Social Security retirement benefit"
    documentation = "The record's age in social_security_retirement_data_year. Zero means not supplied: the data-year projection then reads the record's age in the scoring year, since a projected-year file holds ages fixed. Supply it for a record that ages between its data year and the scoring year. It may not exceed the age in the scoring year or fall more than one year below that age minus the years between, and in the data year itself must equal the age. On a dataset that stores ages for years from the data year on, the stored age must equal it in the data year (or the age in the scoring year when it is not supplied) and lie between it and the age in the scoring year after. A data-year age on a record without a data year raises. On a dataset, every year's file that gives the record the same data year gives the same data-year age (the age in that year where it is not supplied). Store it for calendar years only: an input that core stores for a period other than a calendar year, such as twelve months from July, a month other than January, or two years, raises as it is stored, since core would carry it into later years unchecked. Core stores an input for January alone, or for twelve months from January, as the calendar year's. A whole number: a negative, fractional or non-finite value raises. It is stored as a float, with core's set_input helper for a stock, so that core does not truncate such a value (a data-year age of -0.5 to zero, which would mean not supplied) before it is checked. Core keeps a float input to 32 bits, as it does every float input, so the check judges the stored value: one within a few millionths of a whole age (70.000001) is stored, and read, as that age, as an age input is. A masked entry raises as it is stored."
