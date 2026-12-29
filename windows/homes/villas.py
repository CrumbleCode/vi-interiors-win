"""The rooms of the villas, by hand, up to the walls that each building has.  python -m windows.homes.villas COPIES TABLES RELEASE LISTS ID

Metres from the building's origin, along its own walls; re-measure with a cut through its model."""
from windows.generator.villa import Storey, Villa

VILLAS = {
    # A house of the airfield estate: glass front of two storeys in the north, terrace in the east, a round corner in the south-west.
    'home_tw5_14_lrghouse_03': Villa(
        model='tw5_14_lrghouse_03', floor=-4.56, height=4.0, ceiling=2.95,
        below=Storey(
            rooms={'hall': [(-8.55, -3.3, 2.65, 7.14)], 'living': [(-3.3, 2.95, -2.6, 7.14)], 'dining': [(-3.26, 2.95, 7.14, 11.83)], 'kitchen': [(-3.3, 2.95, -8.0, -2.6)],
                   'laundry': [(-6.25, -3.3, -1.0, 2.65)], 'study': [(-8.06, -3.3, -4.35, -1.0)], 'annex': [(-8.06, -3.3, -9.0, -4.35), (-6.45, -4.0, -10.94, -9.0)],
                   'den': [(-3.3, 0.6, -12.2, -8.0)], 'bath': [(0.6, 2.95, -12.2, -8.0)]},
            open=[('hall', 'living'), ('living', 'dining'), ('living', 'kitchen'), ('kitchen', 'annex')],
            ways=[('hall', 'laundry'), ('laundry', 'living', 0.6), ('laundry', 'study'), ('kitchen', 'den'), ('kitchen', 'bath', 1.8)]),
        above=Storey(
            rooms={'void': [(-8.55, -4.04, 2.65, 4.6), (-8.55, -3.3, 4.6, 7.14)], 'hall': [(-4.04, -2.0, -4.25, 4.6)], 'bed': [(-3.3, 2.95, 4.6, 8.6)],
                   'closet': [(-2.0, 2.95, 2.2, 4.6)], 'bath': [(-2.0, 2.95, -1.0, 2.2)], 'bath2': [(-2.0, 2.95, -4.25, -1.0)], 'bed2': [(-4.04, 2.95, -9.2, -4.25)],
                   'bed3': [(-8.06, -4.04, -7.95, -3.0)], 'study': [(-6.2, -4.04, -1.0, 2.65)], 'laundry': [(-8.06, -4.04, -3.0, -1.0)]},
            open=[('void', 'hall')],
            ways=[('hall', 'bed', -2.65), ('bed', 'closet', 2.3), ('closet', 'bath'), ('hall', 'bath2', -3.3), ('hall', 'bed2', -3.0), ('hall', 'bed3'), ('hall', 'study'), ('hall', 'laundry')]),
        stairs=(-4.1, 3.4, 'east'),
        doors=[('north', -6.07, 7.36, 0.05, 1.7, 2.6), ('west', 0.84, -6.51, 0.0, 2.08, 2.8), ('west', 8.96, -3.41, 0.05, 1.72, 2.55), ('east', 8.55, 3.16, 0.05, 1.72, 2.0),
               ('north', -1.65, 8.78, 4.05, 1.72, 2.35), ('north', 1.37, 8.78, 4.05, 1.72, 2.35), ('south', -0.36, -9.37, 4.05, 1.72, 2.35)]),
    # Its neighbour: a hall behind two storeys of glass in the west, a garage in the north, terrace doors in the east. Upstairs the roofs slope, so rooms stay between them.
    # Left out: the balcony door in the north-west, wider than the wall that is left for it under the roof; and the door upstairs in the east, that opens on a sloping roof.
    'home_tw5_14_lrghouse_02': Villa(
        model='tw5_14_lrghouse_02', floor=-3.8, height=4.0, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(-9.45, -4.4, -2.1, 3.55), (-9.45, -4.4, -4.95, -2.1)], 'living': [(-4.4, 4.95, -1.2, 3.55)], 'dining': [(-4.4, 4.95, -4.95, -1.2)],
                   'kitchen': [(-3.2, 2.75, 3.55, 8.15)], 'garage': [(-11.35, -3.2, 3.55, 9.85)], 'den': [(-14.35, -9.45, -9.6, -2.6)], 'bath': [(-9.45, -7.1, -9.6, -4.95)],
                   'laundry': [(-7.1, -5.4, -9.6, -4.95)], 'study': [(-5.4, 1.7, -9.6, -4.95)]},
            open=[('hall', 'hall_2'), ('hall', 'living'), ('living', 'kitchen')],
            ways=[('living', 'dining', 3.6), ('hall_2', 'dining'), ('hall_2', 'den'), ('hall_2', 'bath'), ('hall_2', 'laundry'), ('dining', 'study'), ('garage', 'kitchen')]),
        above=Storey(
            rooms={'void': [(-9.45, -5.2, -2.1, 3.55)], 'hall': [(-5.2, -3.2, -5.0, 3.55)], 'bed': [(-9.45, -3.95, 3.55, 9.85)], 'closet': [(-3.95, -0.8, 3.55, 5.9)],
                   'bath': [(-3.95, -0.8, 5.9, 8.55)], 'bath2': [(-3.2, -0.6, 0.9, 3.55)], 'study': [(-3.2, -0.6, -5.0, 0.9)], 'bed2': [(-9.45, -5.2, -9.6, -2.1)],
                   'bed3': [(-5.2, -0.6, -9.6, -5.0)]},
            open=[('void', 'hall')],
            ways=[('hall', 'bed'), ('bed', 'closet'), ('bed', 'bath'), ('hall', 'bath2'), ('hall', 'study'), ('hall', 'bed2'), ('hall', 'bed3')]),
        stairs=(-5.25, 2.8, 'east'), low={'study': 3.2}, gates=[('west', 4.35, 9.2, 2.55)],
        doors=[('west', 0.6, -9.8, 0.05, 1.9, 2.05), ('east', 2.14, 5.12, 0.05, 2.0, 2.05), ('east', -3.66, 5.06, 0.05, 2.0, 2.05), ('east', 5.9, 2.95, 0.05, 2.0, 2.05),
               ('north', -10.03, 10.11, 0.0, 0.95, 2.25), ('north', -7.2, 10.05, 0.0, 0.95, 2.1), ('north', -3.93, 10.02, 0.0, 0.95, 2.1)]),
    'home_fi_06_seasidevillage_03': Villa(
        model='fi_06_seasidevillage_03', floor=-4.05, height=3.75, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(4.1, 10.3, 6.2, 12.1)], 'living': [(-6.6, -1.19, -1.3, 6.0)], 'kitchen': [(-1.19, 3.2, -1.3, 6.0)], 'den': [(-11.7, -3.4, -5.67, -1.3), (-11.7, -3.4, -7.7, -5.67)], 'dining': [(10.3, 13.9, 3.8, 8.53), (3.2, 10.3, 3.8, 6.0)], 'bath': [(10.3, 13.9, 8.53, 12.2)], 'study': [(-0.1, 4.1, 6.0, 12.2)], 'laundry': [(-10.5, -6.6, -1.3, 2.2)]},
            open=[('living', 'kitchen')],
            ways=[('hall', 'bath', 10.31), ('hall', 'study', 9.15), ('hall', 'dining', 7.37), ('dining_2', 'kitchen', 4.9), ('living', 'den', -5.0), ('living', 'laundry', 0.45)]),
        above=Storey(
            rooms={'hall': [(3.55, 5.45, 5.7, 11.0)], 'void': [(5.45, 10.25, 6.2, 12.1)], 'closet': [(-5.95, -2.56, -1.0, 3.51)], 'bath2': [(-5.95, -2.56, 3.51, 6.0)], 'bed': [(-2.56, 3.25, -1.0, 6.0), (3.25, 10.95, 3.8, 5.7)], 'bath': [(0.35, 3.55, 6.0, 8.34)], 'bed2': [(0.35, 3.55, 8.34, 12.2)]},
            open=[('void', 'hall')],
            ways=[('hall', 'bed_2', 4.5), ('hall', 'bath', 7.17), ('hall', 'bed2', 9.67), ('bed', 'closet', 1.25), ('bed', 'bath2', 4.75), ('bed', 'bath', 1.8)]),
        stairs=(5.55, 6.98, 'west'), low={'laundry': 3.57, 'den': 3.57, 'kitchen': 3.57, 'living': 3.57},
        doors=[('north', 7.1, 12.26, 0.58, 1.18, 2.24), ('south', -4.98, -7.88, 0.12, 1.98, 2.39), ('south', -9.71, -7.88, 0.12, 1.98, 2.39), ('south', 0.87, -1.44, 0.3, 0.82, 2.36), ('south', 0.89, -1.42, 3.75, 2.51, 2.33), ('south', 8.83, 3.68, 0.3, 2.07, 2.36), ('north', -7.69, 3.01, 0.03, 1.13, 2.21), ('north', -1.49, 6.1, 3.59, 1.22, 2.31), ('west', 7.09, -0.26, 0.0, 1.22, 2.28)]),
    'home_fi_06_seasidevillage_01': Villa(
        model='fi_06_seasidevillage_01', floor=-3.83, height=3.58, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(3.0, 8.8, 4.5, 10.16), (0.9, 3.0, 4.5, 10.8), (4.3, 8.9, 2.3, 4.5)], 'dining': [(-10.7, -2.4, -8.6, -3.04)], 'kitchen': [(-10.7, -2.4, -3.04, 1.8), (-11.96, -10.7, -1.9, 2.9)], 'den': [(8.9, 14.66, 2.3, 10.8)], 'living': [(-2.4, 4.3, -2.1, 4.5), (4.3, 5.5, -0.3, 2.3)], 'bath': [(-5.6, -2.4, 1.8, 5.2)]},
            open=[('living', 'kitchen')],
            ways=[('hall_3', 'den', 3.4), ('hall_3', 'living', 3.42), ('kitchen', 'dining', -6.55), ('living', 'bath', 3.15)]),
        above=Storey(
            rooms={'hall': [(-2.4, 7.9, 2.65, 4.55), (1.3, 3.0, 4.55, 10.75)], 'void': [(3.0, 7.1, 4.55, 10.55)], 'bath': [(-3.5, -0.62, -2.15, 2.65)], 'bed2': [(-0.62, 4.3, -2.15, 2.65), (4.3, 5.5, -0.35, 2.65)], 'bed': [(7.9, 11.9, 2.35, 10.65)]},
            open=[('void', 'hall'), ('void', 'hall_2')],
            ways=[('hall', 'bath', -1.51), ('hall', 'bed2', 1.84), ('hall', 'bed', 3.6)]),
        stairs=(3.78, 4.55, 'south'), low={'kitchen': 2.57},
        doors=[('north', 7.97, 10.82, 0.26, 1.3, 2.48), ('north', -6.64, 2.61, 0.03, 1.13, 2.21), ('north', -0.47, 5.32, 3.58, 1.22, 2.31), ('west', 6.29, 0.79, 0.0, 1.22, 2.28), ('south', -8.7, -8.64, 0.11, 1.98, 2.39), ('south', -3.97, -8.66, 0.11, 1.98, 2.39), ('south', 1.89, -2.22, 0.3, 0.82, 2.36), ('south', 1.92, -2.21, 3.71, 2.52, 2.36), ('west', 0.6, -12.45, 0.07, 2.51, 2.37), ('south', 9.55, 2.22, 0.1, 0.82, 2.36), ('south', 9.57, 2.23, 3.51, 2.51, 2.37)]),
    'home_fi_06_seasidevillage_02': Villa(
        model='fi_06_seasidevillage_02', floor=-4.03, height=3.71, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(-5.5, 0.9, 1.55, 7.75), (0.9, 3.1, 3.55, 9.15), (-7.0, -5.5, 1.35, 6.35), (-2.6, 0.9, 7.75, 9.15)], 'study': [(6.5, 14.7, -10.25, -6.83)], 'living': [(6.5, 14.7, -6.83, 0.75), (14.7, 16.3, -3.65, 1.25)], 'den': [(-16.6, -7.84, 6.35, 14.15), (-7.84, -5.5, 6.35, 7.75)], 'dining': [(-7.84, -2.6, 7.75, 14.15)], 'kitchen': [(0.9, 6.5, -3.85, 3.55), (-0.4, 0.9, -1.85, 1.55)], 'bath': [(6.5, 9.6, 0.75, 3.45)]},
            open=[('living', 'kitchen')],
            ways=[('hall', 'dining', -4.05), ('dining', 'den', 10.95), ('hall_2', 'kitchen', 2.0), ('living', 'study', 10.6), ('living', 'bath', 8.05)]),
        above=Storey(
            rooms={'hall': [(-12.6, -0.9, 7.05, 8.95), (-7.2, -5.5, 3.65, 7.05)], 'void': [(-5.5, 0.9, 1.55, 7.05)], 'closet': [(-13.6, -10.65, 8.95, 14.65)], 'bed2': [(-10.65, -5.38, 8.95, 14.65)], 'bath': [(-5.38, -3.0, 8.95, 14.65)], 'bed': [(0.9, 7.5, -2.66, 3.45), (0.9, 2.7, 3.45, 9.15), (7.5, 9.5, 1.55, 3.45), (-0.9, 0.9, 7.05, 9.15), (-0.5, 0.9, -1.45, 1.55)]},
            open=[('void', 'hall')],
            ways=[('hall', 'bed2', -8.02), ('hall', 'bath', -4.19), ('hall', 'bed_4', 8.0), ('hall', 'closet', -11.62)]),
        stairs=(-4.72, 7.0, 'north'), low={'den': 3.17, 'living': 3.17, 'study': 3.57, 'kitchen': 3.57},
        doors=[('south', -3.97, 1.13, 0.11, 1.22, 2.39), ('south', -10.65, 6.17, 3.71, 1.21, 2.37), ('south', -11.28, 6.18, 0.3, 0.82, 2.36), ('south', 2.11, -3.98, 0.3, 0.82, 2.36), ('south', 2.73, -3.98, 3.71, 1.21, 2.36), ('south', 7.96, -10.41, 0.1, 1.97, 2.4), ('south', 12.68, -10.41, 0.11, 1.97, 2.39), ('east', -1.17, 16.45, 0.07, 2.51, 2.37), ('north', -9.72, 14.77, 0.59, 1.25, 2.27), ('north', 10.66, 0.85, 0.03, 1.13, 2.21), ('east', 10.25, -2.49, 0.0, 1.22, 2.27), ('east', 4.56, 3.24, 0.0, 1.22, 2.28), ('north', 4.48, 3.55, 3.58, 1.22, 2.31)]),
    'home_fi_06_seasidevillage_04': Villa(
        model='fi_06_seasidevillage_04', floor=-4.03, height=3.71, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(-6.6, -0.5, 0.7, 6.6), (-0.5, 1.7, 2.6, 8.3), (-8.1, -6.6, 0.4, 5.4), (-4.0, -0.5, 6.6, 8.3)], 'den': [(-17.8, -8.7, 5.4, 13.3), (-8.7, -6.6, 5.4, 6.6)], 'study': [(-8.7, -4.0, 6.6, 13.3)], 'kitchen': [(5.3, 13.5, -5.49, -0.8), (5.3, 8.5, -11.2, -5.49), (10.9, 13.5, -0.8, 1.9), (13.5, 15.2, -4.5, 0.2)], 'dining': [(8.5, 13.5, -11.2, -5.49)], 'living': [(-0.5, 5.3, -4.8, 2.6), (-1.7, -0.5, -2.3, 0.7)], 'bath': [(5.3, 8.4, -0.8, 2.6)]},
            open=[('living', 'kitchen')],
            ways=[('hall_3', 'den_2', -6.62), ('hall_4', 'study', 7.45), ('hall_2', 'living', 0.6), ('kitchen_2', 'dining', -8.34), ('living', 'bath', 0.9)]),
        above=Storey(
            rooms={'hall': [(-7.3, -5.2, 2.9, 11.2), (-5.2, 2.1, 6.6, 8.3), (-7.6, -5.2, 0.4, 2.9)], 'void': [(-5.2, -0.5, 0.7, 6.6)], 'bed': [(-14.8, -7.3, 5.4, 11.42), (-9.45, -7.3, 11.42, 13.8)], 'closet': [(-14.8, -12.27, 11.42, 13.8)], 'bath2': [(-12.27, -9.45, 11.42, 13.8)], 'bed2': [(-0.5, 6.3, -4.7, 2.6), (-0.5, 1.5, 2.6, 6.6), (6.3, 8.3, 1.1, 2.6), (-1.7, -0.5, -2.3, 0.7)], 'bath': [(-7.3, -3.7, 11.2, 13.8)]},
            open=[('void', 'hall'), ('void', 'hall_2'), ('void', 'hall_3')],
            ways=[('hall', 'bed', 8.3), ('hall_2', 'bed2_2', 0.5), ('hall', 'bath', -6.25), ('bed', 'closet', -13.54), ('bed', 'bath2', -10.86), ('bed_2', 'bath', 12.61)]),
        stairs=(-5.15, 5.82, 'west'),
        doors=[('south', -5.17, 0.27, 0.11, 1.22, 2.39), ('north', -10.92, 13.9, 0.59, 1.13, 2.21), ('north', 9.46, 0.0, 0.03, 1.25, 2.27), ('east', 9.39, -3.69, 0.0, 1.22, 2.27), ('north', -2.46, 8.37, 3.55, 1.22, 2.33), ('east', 3.7, 2.04, 0.0, 1.22, 2.28), ('north', 3.29, 2.69, 3.58, 1.22, 2.31), ('south', 11.48, -11.28, 0.11, 1.98, 2.39), ('south', 6.77, -11.28, 0.11, 1.98, 2.39), ('south', 0.91, -4.84, 0.3, 0.82, 2.36), ('south', 0.88, -4.81, 3.71, 2.51, 2.36), ('south', -6.47, 0.32, 3.71, 1.21, 2.37), ('east', -2.04, 15.25, 0.07, 2.51, 2.37), ('south', -12.48, 5.32, 0.3, 0.82, 2.36), ('south', -12.5, 5.32, 3.71, 2.52, 2.37)]),
    'home_ds_38_mansion02': Villa(
        model='ds_38_mansion02', floor=0.09, height=3.0, ceiling=2.5,
        below=Storey(
            rooms={'hall': [(-9.05, -5.55, 0.65, 6.15)], 'dining': [(-9.45, -0.85, -13.75, -9.23)], 'living': [(-11.25, -4.91, -6.75, 0.65), (-9.45, -4.91, -9.23, -6.75), (-11.25, -9.45, 0.65, 3.95)], 'bed2': [(-4.91, -0.85, -9.23, -5.61)], 'kitchen': [(-4.91, -0.85, -5.61, 0.65)], 'closet': [(-5.55, -0.85, 0.65, 4.33)], 'bed': [(-5.55, -0.85, 4.33, 8.95), (-3.55, -0.85, 8.95, 11.05)], 'bath': [(-9.45, -5.55, 6.15, 8.49)], 'bath2': [(-9.45, -3.65, 8.95, 11.05), (-9.45, -5.55, 8.49, 8.95)]},
            open=[('hall', 'living'), ('living', 'kitchen'), ('living_2', 'dining')],
            ways=[('hall', 'bed', 5.24), ('hall', 'bath', -7.3), ('bed', 'closet', -3.2), ('bed', 'bath2', -4.6), ('living_2', 'bed2', -7.99), ('bed', 'bath', 7.32)]),
        above=Storey(
            rooms={},
            open=[],
            ways=[]),
        stairs=None,
        doors=[('west', 5.14, -9.58, 0.0, 1.09, 2.2), ('west', -7.93, -9.57, 0.02, 0.93, 2.2)]),
}


if __name__ == '__main__':
    import sys
    from windows.generator import generate, villa
    copies, tables, release, lists, name = sys.argv[1:6]
    print(villa.make(generate.game_of(copies, tables, release, lists), name, VILLAS[name]))
