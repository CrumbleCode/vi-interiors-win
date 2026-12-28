"""The rooms of the villas, by hand, up to the walls that each building has.  python -m windows.homes.villas COPIES TABLES RELEASE LISTS ID

Metres from the building's origin, along its own walls; re-measure with a cut through its model."""
from windows.generator.villa import Storey, Villa

VILLAS = {
    # A house of the airfield estate: glass front of two storeys in the north, terrace in the east, a round corner in the south-west.
    'home_tw5_14_lrghouse_03': Villa(
        model='tw5_14_lrghouse_03', floor=-4.56, height=4.0, ceiling=2.95,
        below=Storey(
            rooms={'hall': [(-8.55, -3.3, 2.65, 7.14)], 'living': [(-3.3, 2.95, -2.6, 7.14)], 'dining': [(-3.26, 2.95, 7.14, 11.83)], 'kitchen': [(-3.3, 2.95, -8.0, -2.6)],
                   'den': [(-6.25, -3.3, -1.0, 2.65)], 'study': [(-8.06, -3.3, -4.35, -1.0)], 'annex': [(-8.06, -3.3, -9.0, -4.35), (-6.45, -4.0, -10.94, -9.0)],
                   'laundry': [(-3.3, 0.6, -12.2, -8.0)], 'bath': [(0.6, 2.95, -12.2, -8.0)]},
            open=[('hall', 'living'), ('living', 'dining'), ('living', 'kitchen'), ('kitchen', 'annex')],
            ways=[('hall', 'den'), ('den', 'living', 0.6), ('den', 'study'), ('kitchen', 'laundry'), ('kitchen', 'bath', 1.8)]),
        above=Storey(
            rooms={'void': [(-8.55, -4.04, 2.65, 4.6), (-8.55, -3.3, 4.6, 7.14)], 'hall': [(-4.04, -2.0, -4.25, 4.6)], 'bed': [(-3.3, 2.95, 4.6, 8.6)],
                   'closet': [(-2.0, 2.95, 2.2, 4.6)], 'bath': [(-2.0, 2.95, -1.0, 2.2)], 'bath2': [(-2.0, 2.95, -4.25, -1.0)], 'bed2': [(-4.04, 2.95, -9.2, -4.25)],
                   'bed3': [(-8.06, -4.04, -7.95, -3.0)], 'study': [(-6.2, -4.04, -1.0, 2.65)], 'laundry': [(-8.06, -4.04, -3.0, -1.0)]},
            open=[('void', 'hall')],
            ways=[('hall', 'bed', -2.65), ('bed', 'closet', 0.5), ('closet', 'bath'), ('hall', 'bath2', -3.3), ('hall', 'bed2', -3.0), ('hall', 'bed3'), ('hall', 'study'), ('hall', 'laundry')]),
        stairs=(-4.1, 3.4, 'east'),
        doors=[('north', -6.07, 7.36, 0.05, 1.7, 2.6), ('west', 0.84, -6.51, 0.0, 2.08, 2.8), ('west', 8.96, -3.41, 0.05, 1.72, 2.55), ('east', 8.55, 3.16, 0.05, 1.72, 2.0),
               ('north', -1.65, 8.78, 4.05, 1.72, 2.35), ('north', 1.37, 8.78, 4.05, 1.72, 2.35), ('south', -0.36, -9.37, 4.05, 1.72, 2.35)]),
}


if __name__ == '__main__':
    import sys
    from windows.generator import generate, villa
    copies, tables, release, lists, name = sys.argv[1:6]
    print(villa.make(generate.game_of(copies, tables, release, lists), name, VILLAS[name]))
