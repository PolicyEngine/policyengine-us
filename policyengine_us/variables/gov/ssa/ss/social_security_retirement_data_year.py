from policyengine_us.model_api import *


class social_security_retirement_data_year(Variable):
    value_type = float
    quantity_type = STOCK
    default_value = 0
    entity = Person
    definition_period = YEAR
    label = "Data year of the stored Social Security retirement benefit"
    documentation = "Pure supplied year of social_security_retirement_data_year_reported, the reported retirement benefit that the data-year projection starts from. Zero means none. No formula or uprating: a file for any scoring year carries it unchanged. The projection never infers a data year, and a data-year amount without one raises an error. On a dataset, scoring a year whose file gives an earlier data year raises where another year's file from that data year on gives a different positive data year. Store it for calendar years only: an input that core stores for a period other than a calendar year, such as twelve months from July, a month other than January, or two years, raises as it is stored, since core would carry it into later years unchecked. Core stores an input for January alone, or for twelve months from January, as the calendar year's. A whole number: a negative, fractional or non-finite value raises. It is stored as a float, with core's set_input helper for a stock, so that core does not truncate such a value to a valid year before it is checked. Core keeps a float input to 32 bits, as it does every float input, so the check judges the stored value: one within about 0.00006 of a whole year (2024.00001) is stored, and read, as that year. A masked entry raises as it is stored."
