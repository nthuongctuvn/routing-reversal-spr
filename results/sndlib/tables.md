# SNDlib study

## Overall

- instances: 3168
- without A at the target ratio (no_A): 288
- remaining: 2880
- optimal: 1756
- infeasible: 1124
- time limit or budget reached: 0
- errors: 0
- largest wall time per instance (s): 0.97
- total wall time (min): 4.4
- optimal instances uncongested over the whole box: 53.6%

## Algorithms on optimal instances

```
capmode                 uniform     prop
optimal                  598.00  1158.00
s_equals_ceil_Y          598.00  1080.00
max_s_minus_ceil_Y         0.00     1.00
s_equals_Gamma           573.00      NaN
needed_milp                0.00    78.00
median_s_pct               3.79     0.83
max_s_pct                 16.67    14.88
greedy_not_optimal         0.00    72.00
greedy_max_ratio           1.00     1.33
helly3_not_optimal         2.00      NaN
helly3_max_ratio           1.20      NaN
round_rand_not_optimal     0.00     2.00
round_rand_max_ratio       1.00     1.33
round_pair_not_optimal     0.00     0.00
round_pair_max_ratio       1.00     1.00
```

## Share of reversible instances

```
beta            0.5    1.0    2.0    4.0
capmode delta                           
prop    0.00   69.2  100.0  100.0  100.0
        0.01   38.3   80.8   90.0   94.2
        0.02   31.7   76.7   90.0   94.2
uniform 0.00   23.3   39.2   60.0   81.7
        0.01   12.5   25.8   45.0   70.8
        0.02    6.7   22.5   41.7   69.2
```

## Results by surge factor beta

```
capmode               prop                        uniform                        
beta                   0.5     1.0     2.0    4.0     0.5     1.0     2.0     4.0
instances            360.0  360.00  360.00  360.0  360.00  360.00  360.00  360.00
reversible           167.0  309.00  336.00  346.0   51.00  105.00  176.00  266.00
reversible_pct        46.4   85.80   93.30   96.1   14.20   29.20   48.90   73.90
networks_reversible   11.0   11.00   11.00   11.0    5.00    6.00    9.00    9.00
median_s_pairs         3.0    3.00    2.00    1.0    6.00    4.00    5.00    5.00
median_s_pct           2.2    1.52    0.83    0.4    8.33    6.06    4.35    3.03
uncongested_pct      100.0  100.00    0.00    0.0  100.00  100.00   90.30   56.40
```

## Optimal s* per network (% of uncertain ODs)

```
                  n      m       K  size_prop  size_uniform  median_prop  median_uniform  max_prop  max_uniform
net                                                                                                            
polska         12.0   36.0    66.0      113.0          98.0         1.52            6.06      9.09        12.12
nobel-us       14.0   42.0    91.0      129.0         110.0         1.10            4.35      6.59        15.22
nobel-germany  17.0   52.0   121.0      107.0          74.0         0.83            3.57     14.88        10.71
abilene        12.0   30.0   132.0      120.0          31.0         1.52           13.64     13.64        16.67
atlanta        15.0   44.0   210.0       55.0          25.0         0.48            3.81      6.67         8.57
france         25.0   90.0   300.0      112.0          63.0         1.00            4.24      7.33        11.52
geant          22.0   72.0   462.0       97.0           NaN         0.22             NaN      1.95          NaN
janos-us       26.0   84.0   650.0      108.0          48.0         0.31            3.55      4.62         6.21
germany50      50.0  176.0   662.0      126.0         107.0         0.15            1.81      8.46         7.85
cost266        37.0  114.0  1332.0      107.0          42.0         0.90            3.37      6.16         6.44
ta2            65.0  216.0  1614.0       84.0           NaN         0.12             NaN      3.10          NaN
```

## Configuration A

```
atype                     milp      ospf
configurations          66.000    54.000
instances             1584.000  1296.000
median_rerouted          2.000    77.000
median_rerouted_pct      0.800    20.800
median_ratio             0.868     0.786
median_g                 0.053     0.086
reversible_pct          55.500    67.700
median_s_pct_uniform     4.240     3.570
median_s_pct_prop        0.830     0.830
```
