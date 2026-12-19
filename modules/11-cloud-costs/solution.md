# Module 11 reference solution

Spoilers. See it with `./lab solution 11`.

## The functions

```python
def servers_needed(peak, per_100, headroom, sites, spares_ratio):
    per_site = ceil(round(peak * (1 + headroom) / 100 * per_100, 9))
    total = per_site * sites
    return total + ceil(round(total * spares_ratio, 9))
```

The cost functions follow their docstrings line by line and return a breakdown plus `total`. `recommend` picks the minimum total.

## Worked by hand, example assumptions

- Cloud: compute 60 x 40 x 1.25 = 3,000; database 3,000 x 1.25 = 3,750; storage 4 x 25 = 100; egress 10 x 90 = 900; people 0.5 x 15,000 = 7,500. Total 15,250.
- Dedicated: 4 servers per site x 2 = 8; rent 3,200; bandwidth 0 (160 TB included); storage 40; people 15,000; migration 60,000 / 24 = 2,500. Total 20,740.
- Owned: 8 + ceil(1.6) = 10 servers; hardware 10 x 9,000 / 60 = 1,500; colo 1,500; transit 20; storage 20; people 22,500; migration 2,500. Total 28,040.

## Sweeps

Owned becomes cheapest at 30,000 peak requests a second, or at 0.5 people for operations. Making load flat (`avg_rps` close to `peak_rps`) erodes the cloud's lead, because autoscaling no longer saves anything.

## Challenge

Bisection on `gap(value) = total[cheaper_then] - total[cheaper_before]`. Return `None` unless the gap is positive at `low` and not positive at `high`. With the example inputs it returns about 21,000 for owned versus cloud. Checking values nearby shows the gap crossing zero more than once between 20,000 and 21,000: each added server (and each extra spare) is a step. That is why the honest answer is "around 20,000", not one exact number. Dedicated never beats cloud in the range: per request of peak traffic, rented hardware at two sites costs slightly more than cloud compute on average traffic, and dedicated also carries more people cost.
