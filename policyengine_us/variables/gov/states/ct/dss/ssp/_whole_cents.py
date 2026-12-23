from policyengine_us.model_api import *

# Dollars. Each is wider than the storage error where it is used, and narrower
# than the gap between two amounts there. See whole_cents.
TOLERANCE = 0.00019
GROSS_INCOME_TOLERANCE = 0.0004


def whole_cents(amount, tolerance=TOLERANCE):
    """A monthly dollar amount as a number of whole cents, half a cent going up.

    The model stores amounts as float32, so $599.94 a year can come out just
    above or just below $49.995 a month, depending on how many sources it is
    split across. The tolerance makes an exact half cent go up either way.

    It must exceed the storage error, and an amount one step below a half cent
    must still go down. Yearly cents make monthly amounts move in steps of 1/12
    cent ($0.00083). Counting half of earnings makes that 1/24 cent ($0.00042),
    and splitting a couple's SSI makes it 1/48 cent ($0.00021).

    Safe range, measured for up to five income sources:
    - TOLERANCE: up to $900 a month before disregards. The error reaches
      $0.00018 there. In 1/48-cent steps, where the error is also quartered,
      it is safe up to about $300 a month of earnings.
    - GROSS_INCOME_TOLERANCE, for amounts in 1/12-cent steps only: up to about
      $1,900 a month. At the $2,982 limit the error can reach $0.00065, so the
      two yearly totals next to the half cent above it ($35,784.05 and
      $35,784.06) can, rarely, round the wrong way when split across several
      sources. A total exactly at the limit always passes, because it is far
      from a half cent.
    """
    dollars = np.asarray(amount, dtype=np.float64)
    return np.floor((dollars + tolerance) * 100 + 0.5)
