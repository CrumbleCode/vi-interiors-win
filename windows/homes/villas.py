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
    # Left out: the balcony door in the north-west, wider than the wall that is left for it under the roof.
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
               ('north', -10.03, 10.11, 0.0, 0.95, 2.25), ('north', -7.2, 10.05, 0.0, 0.95, 2.1), ('north', -3.93, 10.02, 0.0, 0.95, 2.1), ('east', -5.63, -0.32, 4.0, 0.85, 2.05)]),
}


if __name__ == '__main__':
    import sys
    from windows.generator import generate, villa
    copies, tables, release, lists, name = sys.argv[1:6]
    print(villa.make(generate.game_of(copies, tables, release, lists), name, VILLAS[name]))
