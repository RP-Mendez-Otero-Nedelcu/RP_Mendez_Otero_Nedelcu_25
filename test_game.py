"""Offline tests for the four-level campaign and arcade mechanics."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
import unittest
from unittest.mock import patch
import pygame
from game import (Juego, Comida, Obstaculo, LEVELS, AREA, INTRO_SECONDS,
                  EXPLOSION_SECONDS, MAGNET_SECONDS, MAGNET_RADIUS, MAGNET_LEVEL,
                  MAGNET_FOODS, PARTY_LEVEL, PARTY_SECONDS)

class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Juego(seed=24)
    @classmethod
    def tearDownClass(cls):
        pygame.quit()
    def setUp(self):
        self.g.reset()
        self.g.update(INTRO_SECONDS)
    def item(self, kind='burger', lane=0):
        cls = Obstaculo if kind in ('tomato', 'lettuce') else Comida
        return cls(kind, lane, self.g.player.level, self.g.images)
    def complete(self):
        self.g.player.weight = self.g.config.target - 100
        self.g.collect(self.item())
    def test_intro_freezes_timer(self):
        g = self.g
        g.reset()
        g.update(1)
        self.assertEqual((g.state, g.remaining, g.lives, g.food), ('level_intro', 55, 3, []))
        g.update(INTRO_SECONDS)
        self.assertEqual(g.state, 'playing')
    def test_each_level_rewards_integer_grams(self):
        for i, cfg in enumerate(LEVELS):
            self.g.start_level(i)
            self.g.update(INTRO_SECONDS)
            self.g.collect(self.item())
            self.assertEqual(self.g.player.weight, cfg.start + cfg.junk)
            self.assertIsInstance(self.g.player.weight, int)
    def test_combo_and_vegetable_reset(self):
        g = self.g
        for _ in range(3): g.collect(self.item())
        self.assertEqual((g.player.weight, g.combo), (74800, 0))
        g.collect(self.item())
        g.collect(self.item('tomato'))
        self.assertEqual((g.player.weight, g.combo), (74000, 0))
    def test_golden_combo_reward(self):
        g = self.g
        g.collect(self.item())
        g.collect(self.item())
        item = self.item('golden_burger')
        self.assertEqual(item.speed, 247.5)
        g.collect(item)
        self.assertEqual((g.player.weight, g.combo), (77200, 0))
    def test_checkpoint_clears_objects_not_lives(self):
        g = self.g
        g.lives = 2
        g.food = [self.item('tomato')]
        g.held = [pygame.K_UP]
        self.complete()
        self.assertEqual((g.state, g.player.level, g.player.weight), ('level_intro', 1, 95000))
        self.assertEqual((g.lives, g.food, g.held, g.combo), (2, [], [], 0))
        g.collect(self.item())
        self.assertEqual(g.player.weight, 95000)
    def test_no_demotion(self):
        g = self.g
        g.start_level(2)
        g.update(INTRO_SECONDS)
        g.collect(self.item('lettuce'))
        self.assertEqual((g.player.level, g.player.rect.width), (2, 91))
    def test_retry_same_level_after_weight_failure(self):
        g = self.g
        g.start_level(2)
        g.update(INTRO_SECONDS)
        g.player.weight = g.config.floor + g.config.healthy
        g.collect(self.item('tomato'))
        self.assertEqual((g.lives, g.player.level, g.player.weight, g.remaining), (2, 2, 125000, 60))
        self.assertEqual(g.state, 'level_intro')
    def test_three_timeouts_end_campaign(self):
        g = self.g
        for lives in (2, 1, 0):
            g.remaining = .01
            g.update(.1)
            self.assertEqual(g.lives, lives)
            if lives: g.update(INTRO_SECONDS)
        self.assertEqual((g.state, g.reason), ('end', 'time'))
    def test_last_life_weight_failure(self):
        g = self.g
        g.lives = 1
        g.player.weight = 51000
        g.collect(self.item('lettuce'))
        self.assertEqual((g.state, g.reason, g.lives), ('end', 'weight', 0))
    def test_bonus_not_repeated_on_retry(self):
        g = self.g
        self.complete()
        self.assertEqual(g.remaining, 66)
        g.update(INTRO_SECONDS)
        g.lose_life('time')
        self.assertEqual(g.remaining, 58)
    def test_victory_waits_for_explosion(self):
        g = self.g
        g.start_level(3)
        g.update(INTRO_SECONDS)
        self.complete()
        self.assertEqual(g.state, 'exploding')
        weight, timer = g.player.weight, g.remaining
        g.collect(self.item('tomato'))
        g.update(.8)
        g.draw()
        self.assertEqual((g.player.weight, g.remaining), (weight, timer))
        self.assertGreater(len(g.shards), 100)
        g.update(EXPLOSION_SECONDS)
        self.assertEqual((g.state, g.reason), ('end', 'victory'))
    def test_restart(self):
        g = self.g
        g.start_level(3)
        g.lives = 0
        g.finish('time')
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.assertEqual((g.lives, g.player.level, g.bonus_used, g.state), (3, 0, False, 'level_intro'))
    def test_pause_preserves_animation(self):
        g = self.g
        for state in ('playing', 'level_intro', 'exploding'):
            if state == 'exploding': g.start_explosion()
            else: g.state = state
            t, seconds = g.animation_time, g.remaining
            g.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
            g.update(20)
            self.assertEqual((g.animation_time, g.remaining), (t, seconds))
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
            self.assertEqual(g.state, state)
    def test_lanes(self):
        for lane in range(12):
            item = self.item(lane=lane)
            self.assertFalse(pygame.Rect(0, 0, 1280, 720).colliderect(item.rect))
            expected = (0, 1 if lane%2==0 else -1) if lane<6 else (1 if lane%2==0 else -1, 0)
            self.assertEqual(item.direction.xy, expected)
            item.update(20, 0)
            self.assertTrue(item.expired())
    def test_movement_and_sizes(self):
        p = self.g.player
        pos = p.position.copy()
        p.update(.1, [pygame.K_UP, pygame.K_RIGHT])
        self.assertEqual(p.position.y, pos.y)
        self.assertAlmostEqual(p.position.x-pos.x, 26)
        for i in range(4):
            p.level = i
            p.resize()
            for key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
                p.update(100, [key])
                self.assertTrue(AREA.contains(p.rect))
    def test_fast_collision_once(self):
        g = self.g
        item = self.item('golden_burger', 6)
        item.position.update(g.player.position.x-50, g.player.position.y)
        item.rect.center = item.position
        g.food = [item]
        g.spawn_in = 20
        g.update(.25)
        g.update(.1)
        self.assertEqual(g.player.weight, 74800)
        self.assertNotIn(item, g.food)
    def test_vegetables_and_progressive_traffic(self):
        g = self.g
        previous = 0
        for i, cfg in enumerate(LEVELS):
            g.player.level = i
            self.assertGreater(1/cfg.spawn_seconds, previous)
            previous = 1/cfg.spawn_seconds
            count = 0
            for _ in range(2000):
                g.food.clear()
                g.spawn()
                count += isinstance(g.food[0], Obstaculo)
            self.assertAlmostEqual(count/2000, cfg.healthy_chance, delta=.04)
    def test_screens_render(self):
        g = self.g
        for state in ('welcome', 'playing', 'paused', 'level_intro', 'end'):
            g.state = state
            g.reason = 'victory' if state=='end' else ''
            g.draw()
        g.start_explosion()
        for t in (0, .4, .46, 1, 2.7):
            g.animation_time = t
            g.draw()
        self.assertEqual(g.screen.get_size(), (1280, 720))


    def test_dash_distance_axis_and_cooldown(self):
        p = self.g.player
        origin = p.position.copy()
        self.assertTrue(p.dash([pygame.K_UP, pygame.K_RIGHT]))
        p.update(.16, [pygame.K_UP])
        self.assertAlmostEqual(p.position.x-origin.x, 120)
        self.assertEqual(p.position.y, origin.y)
        self.assertFalse(p.dash([]))
        self.g.spawn_in = 100
        self.g.update(4)
        self.assertTrue(p.dash([]))

    def test_dash_is_not_invulnerable(self):
        g = self.g
        item = self.item('tomato', 6)
        item.position = g.player.position + pygame.Vector2(70, 0)
        item.rect.center = item.position
        g.food = [item]
        g.spawn_in = 100
        g.player.dash([pygame.K_RIGHT])
        g.update(.16)
        self.assertEqual(g.player.weight, 68000)

    def test_shield_absorbs_one_hit_without_changing_combo(self):
        g = self.g
        g.collect(self.item())
        weight, combo = g.player.weight, g.combo
        g.collect(self.item('shield'))
        g.collect(self.item('tomato'))
        self.assertEqual((g.player.weight, g.combo, g.player.shield_left), (weight, combo, 0))
        g.collect(self.item('tomato'))
        self.assertEqual((g.player.weight, g.combo), (weight-2000, 0))

    def test_shield_expires_and_does_not_stack(self):
        g = self.g
        g.collect(self.item('shield'))
        g.player.shield_left = 5
        g.collect(self.item('shield'))
        self.assertEqual(g.player.shield_left, 5)
        g.spawn_in = 100
        g.update(5.01)
        self.assertEqual(g.player.shield_left, 0)

    def test_wave_warns_before_outside_spawns(self):
        g = self.g
        g.wave_in = 0
        g.update_specials(0)
        lanes = g.wave_lanes.copy()
        self.assertEqual(len(lanes), 2)
        self.assertEqual(g.wave_warning, 1)
        self.assertEqual(g.food, [])
        g.update_specials(.99)
        self.assertEqual(g.food, [])
        g.update_specials(.02)
        self.assertEqual({f.lane for f in g.food}, set(lanes))
        self.assertTrue(all(isinstance(f, Obstaculo) for f in g.food))
        self.assertTrue(all(not pygame.Rect(0,0,1280,720).colliderect(f.rect) for f in g.food))

    def test_ability_timers_pause_and_reset_at_checkpoint(self):
        g = self.g
        g.player.dash([])
        g.collect(self.item('shield'))
        g.wave_in = 0
        g.update_specials(0)
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        g.update(10)
        self.assertEqual((g.player.dash_cooldown, g.player.shield_left, g.wave_warning), (4,12,1))
        g.start_level(1)
        self.assertEqual((g.player.dash_cooldown, g.player.shield_left, g.wave_warning), (0,0,0))

    def test_final_rush_increases_spawn_frequency(self):
        g = self.g
        g.remaining = 9
        g.spawn_in = 0
        g.update(.01)
        self.assertAlmostEqual(g.spawn_in, g.config.spawn_seconds*.75)
        g.draw()

    def magnet_level(self):
        """Isolate the power-up from ordinary traffic and other timed events."""
        g = self.g
        g.start_level(MAGNET_LEVEL)
        g.update(INTRO_SECONDS)
        g.spawn_in = g.golden_in = g.shield_in = g.wave_in = g.magnet_in = g.party_in = 100
        return g

    def place_item(self, kind, position, lane=6):
        item = self.item(kind, lane)
        item.position.update(position)
        item.rect.center = item.position
        return item

    def test_magnet_pickup_unlocks_from_level_three(self):
        g = self.g
        self.assertEqual(MAGNET_LEVEL, 2)
        for level in range(len(LEVELS)):
            with self.subTest(level=level):
                g.start_level(level)
                spawned = g.spawn(kind='magnet_burger')
                self.assertEqual(spawned, level >= MAGNET_LEVEL)
                self.assertEqual(len(g.food), int(level >= MAGNET_LEVEL))
                self.assertEqual(g.player.magnet_left, 0)

    def test_magnet_pickup_collision_rewards_combo_and_activates(self):
        g = self.magnet_level()
        g.collect(self.item())
        g.collect(self.item())
        special = self.place_item('magnet_burger', g.player.position)
        g.food = [special]
        g.update(.01)
        self.assertNotIn(special, g.food)
        self.assertEqual(g.player.weight, g.config.start + 4*g.config.junk)
        self.assertEqual(g.combo, 0)
        self.assertAlmostEqual(g.player.magnet_left, MAGNET_SECONDS)

    def test_magnet_collects_food_from_a_lane_that_would_miss(self):
        g = self.magnet_level()
        position = g.player.position + pygame.Vector2(-180, -120)
        food = self.place_item('burger', position)
        # A horizontal item on this row passes above the collision body.
        self.assertLess(food.rect.bottom, g.player.rect.top)
        g.food = [food]
        g.update(.2)
        self.assertEqual(food.position.y, position.y)
        self.assertEqual(g.player.weight, g.config.start)
        g.player.magnet_left = MAGNET_SECONDS
        before = food.position.distance_to(g.player.position)
        g.update(.1)
        self.assertLess(food.position.distance_to(g.player.position), before)
        self.assertGreater(food.position.y, position.y)
        for _ in range(30):
            if food not in g.food:
                break
            g.update(.1)
        self.assertNotIn(food, g.food)
        self.assertEqual(g.player.weight, g.config.start + g.config.junk)
        self.assertGreater(g.player.magnet_left, 0)

    def test_magnet_attracts_only_weight_gain_food(self):
        g = self.magnet_level()
        target = g.player.position.copy()
        origin = target + pygame.Vector2(-180, -120)
        for kind in MAGNET_FOODS:
            with self.subTest(kind=kind):
                food = self.place_item(kind, origin)
                direction = food.direction.copy()
                food.update(.1, MAGNET_LEVEL, target)
                self.assertGreater(food.position.y, origin.y)
                self.assertLess(food.position.distance_to(target), origin.distance_to(target))
                self.assertEqual(food.direction, direction)
        for kind in ('tomato', 'lettuce', 'shield', 'magnet_burger', 'party_pizza'):
            with self.subTest(kind=kind):
                food = self.place_item(kind, origin)
                direction = food.direction.copy()
                food.update(.1, MAGNET_LEVEL, target)
                self.assertEqual(food.position, origin + direction*food.speed*.1)
                self.assertEqual(food.direction, direction)

    def test_magnet_radius_and_movement_do_not_overshoot(self):
        g = self.magnet_level()
        target = g.player.position.copy()
        outside = self.place_item('pizza', target + pygame.Vector2(-MAGNET_RADIUS-1, 0), lane=0)
        origin = outside.position.copy()
        outside.update(.1, MAGNET_LEVEL, target)
        self.assertEqual(outside.position, origin + outside.direction*outside.speed*.1)
        inside = self.place_item('pizza', target + pygame.Vector2(-MAGNET_RADIUS+1, 0), lane=0)
        inside.update(.1, MAGNET_LEVEL, target)
        self.assertGreater(inside.position.x, target.x-MAGNET_RADIUS+1)
        for kind in MAGNET_FOODS:
            with self.subTest(kind=kind):
                nearby = self.place_item(kind, target + pygame.Vector2(-3, -4))
                direction = nearby.direction.copy()
                nearby.update(.25, MAGNET_LEVEL, target)
                self.assertAlmostEqual(nearby.position.distance_to(target), 0)
                self.assertEqual(nearby.direction, direction)

    def test_magnet_expires_and_stops_attracting(self):
        g = self.magnet_level()
        g.player.magnet_left = MAGNET_SECONDS
        g.update(MAGNET_SECONDS+.01)
        self.assertEqual(g.player.magnet_left, 0)
        food = self.place_item('pizza', g.player.position + pygame.Vector2(-180, -120))
        origin = food.position.copy()
        g.food = [food]
        g.update(.2)
        self.assertAlmostEqual(food.position.y, origin.y)
        self.assertEqual(g.player.weight, g.config.start)

    def test_magnet_pause_checkpoint_and_timeout(self):
        g = self.magnet_level()
        g.player.magnet_left = 6
        g.magnet_in = 10
        food = self.place_item('burger', g.player.position + pygame.Vector2(-180, -120))
        origin = food.position.copy()
        g.food = [food]
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        g.update(20)
        self.assertEqual((g.player.magnet_left, g.magnet_in), (6, 10))
        self.assertEqual(food.position, origin)
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        g.update(.1)
        self.assertAlmostEqual(g.player.magnet_left, 5.9)
        self.assertLess(food.position.distance_to(g.player.position), origin.distance_to(g.player.position))
        self.complete()
        self.assertEqual((g.player.level, g.player.magnet_left, g.food), (3, 0, []))
        g = self.magnet_level()
        g.player.magnet_left = 6
        g.remaining = .01
        g.update(.1)
        self.assertEqual((g.state, g.player.level, g.player.magnet_left), ('level_intro', MAGNET_LEVEL, 0))
        self.assertGreaterEqual(g.magnet_in, 4)
        self.assertLessEqual(g.magnet_in, 6)

    def test_magnet_schedule_and_no_duplicate_pickups(self):
        g = self.g
        for level in range(len(LEVELS)):
            with self.subTest(level=level):
                g.start_level(level)
                g.update(INTRO_SECONDS)
                g.shield_in = g.wave_in = g.party_in = 1000
                if level < MAGNET_LEVEL:
                    g.update_specials(100)
                    self.assertFalse(any(f.kind == 'magnet_burger' for f in g.food))
                    continue
                first = g.magnet_in
                self.assertGreaterEqual(first, 4)
                self.assertLessEqual(first, 6)
                g.update_specials(first-.01)
                self.assertEqual(g.food, [])
                g.update_specials(.02)
                self.assertEqual([f.kind for f in g.food], ['magnet_burger'])
                self.assertGreaterEqual(g.magnet_in, 14)
                self.assertLessEqual(g.magnet_in, 18)
                g.magnet_in = 0
                g.update_specials(0)
                self.assertEqual([f.kind for f in g.food], ['magnet_burger'])
                g.food.clear()
                g.player.magnet_left = MAGNET_SECONDS
                g.magnet_in = 0
                g.update_specials(0)
                self.assertEqual(g.food, [])
                g.player.magnet_left = 0
                g.magnet_in = 0
                g.update_specials(0)
                self.assertEqual([f.kind for f in g.food], ['magnet_burger'])

    def test_magnet_schedule_retries_when_all_entries_are_blocked(self):
        g = self.magnet_level()
        g.food = [self.item(lane=lane) for lane in range(12)]
        g.magnet_in = 0
        g.update_specials(0)
        self.assertFalse(any(f.kind == 'magnet_burger' for f in g.food))
        self.assertAlmostEqual(g.magnet_in, .5)
        g.food.clear()
        g.update_specials(.25)
        self.assertEqual(g.food, [])
        g.update_specials(.25)
        self.assertEqual([f.kind for f in g.food], ['magnet_burger'])
        self.assertGreaterEqual(g.magnet_in, 14)
        self.assertLessEqual(g.magnet_in, 18)

    def test_party_pickup_unlocks_from_level_three_and_does_not_duplicate(self):
        g = self.g
        self.assertEqual(PARTY_LEVEL, 2)
        for level in range(len(LEVELS)):
            with self.subTest(level=level):
                g.start_level(level)
                self.assertEqual(g.player.party_left, 0)
                self.assertEqual(g.spawn(kind='party_pizza', lane=0), level >= PARTY_LEVEL)
                if level < PARTY_LEVEL:
                    self.assertEqual(g.food, [])
                    continue
                self.assertFalse(g.spawn(kind='party_pizza', lane=1))
                self.assertEqual(len(g.food), 1)
                g.food.clear()
                g.player.party_left = PARTY_SECONDS
                self.assertFalse(g.spawn(kind='party_pizza', lane=1))
                self.assertEqual(g.food, [])
                g.player.party_left = 0
                self.assertTrue(g.spawn(kind='party_pizza', lane=1))

    def test_party_converts_existing_vegetables_without_teleporting(self):
        g = self.magnet_level()
        vegetables = [self.place_item('tomato', (510, 230), lane=0),
                      self.place_item('lettuce', (790, 470), lane=9)]
        vegetables[0].direction.update(-1, 0)
        for age, vegetable in enumerate(vegetables, start=2):
            vegetable.age = age+.25
        unaffected = [self.item(kind, lane=lane)
                      for lane, kind in enumerate(('burger', 'pizza', 'golden_burger',
                                                   'shield', 'magnet_burger'))]
        g.food = vegetables + unaffected
        before = [(v.position.copy(), v.direction.copy(), v.lane, v.age)
                  for v in vegetables]
        g.collect(self.item('party_pizza'))
        self.assertAlmostEqual(g.player.party_left, PARTY_SECONDS)
        self.assertEqual(g.player.weight, g.config.start + g.config.junk)
        self.assertEqual(g.combo, 1)
        self.assertEqual(len(g.food), len(vegetables) + len(unaffected))
        for old, converted, (position, direction, lane, age) in zip(vegetables, g.food, before):
            self.assertIsNot(converted, old)
            self.assertIsInstance(converted, Comida)
            self.assertNotIsInstance(converted, Obstaculo)
            self.assertIn(converted.kind, ('burger', 'pizza'))
            self.assertEqual((converted.position, converted.direction, converted.lane, converted.age),
                             (position, direction, lane, age))
            self.assertEqual(converted.rect.center, tuple(position))
            self.assertNotIn(old, g.food)
        for actual, original in zip(g.food[2:], unaffected):
            self.assertIs(actual, original)

    def test_party_pickup_collision_handles_multiple_replaced_vegetables(self):
        g = self.magnet_level()
        special = self.place_item('party_pizza', g.player.position)
        vegetables = [self.place_item(kind, g.player.position + pygame.Vector2(dx, 0))
                      for kind, dx in (('tomato', -10), ('lettuce', 10))]
        # Pickup first replaces objects still present in the collision-loop snapshot.
        g.food = [special] + vegetables
        g.update(.01)
        self.assertEqual(g.food, [])
        self.assertEqual(g.player.weight, g.config.start + 4*g.config.junk)
        self.assertEqual(g.combo, 0)
        self.assertEqual(g.lives, 3)
        self.assertAlmostEqual(g.player.party_left, PARTY_SECONDS)

    def test_party_pickup_receives_the_normal_third_item_combo(self):
        g = self.magnet_level()
        g.collect(self.item('burger'))
        g.collect(self.item('pizza'))
        special = self.place_item('party_pizza', g.player.position)
        g.food = [special]
        g.update(.01)
        self.assertEqual(g.player.weight, g.config.start + 4*g.config.junk)
        self.assertEqual(g.combo, 0)
        self.assertAlmostEqual(g.player.party_left, PARTY_SECONDS)

    def test_party_converts_random_explicit_and_wave_vegetable_spawns(self):
        g = self.magnet_level()
        g.player.party_left = PARTY_SECONDS
        for lane, kind in enumerate(('tomato', 'lettuce')):
            self.assertTrue(g.spawn(kind=kind, lane=lane))
        self.assertTrue(all(f.kind in ('burger', 'pizza') and not isinstance(f, Obstaculo)
                            for f in g.food))
        with patch.object(g.rng, 'random', return_value=0):
            for _ in range(12):
                g.food.clear()
                self.assertTrue(g.spawn())
                self.assertIn(g.food[0].kind, ('burger', 'pizza'))
                self.assertNotIsInstance(g.food[0], Obstaculo)
        g.food.clear()
        g.wave_in = 0
        g.update_specials(0)
        lanes = set(g.wave_lanes)
        self.assertEqual(len(lanes), 2+PARTY_LEVEL)
        g.update_specials(1)
        self.assertEqual({f.lane for f in g.food}, lanes)
        self.assertTrue(all(f.kind in ('burger', 'pizza') and not isinstance(f, Obstaculo)
                            for f in g.food))

    def test_party_expiration_keeps_converted_food_and_allows_vegetables_again(self):
        g = self.magnet_level()
        g.food = [self.item('tomato', lane=6)]
        g.collect(self.item('party_pizza'))
        converted = g.food[0]
        kind = converted.kind
        g.update(PARTY_SECONDS+.01)
        self.assertEqual(g.player.party_left, 0)
        self.assertIn(converted, g.food)
        self.assertEqual(converted.kind, kind)
        self.assertNotIsInstance(converted, Obstaculo)
        self.assertTrue(g.spawn(kind='tomato', lane=0))
        self.assertIsInstance(g.food[-1], Obstaculo)

    def test_party_and_magnet_combine_to_collect_converted_food(self):
        g = self.magnet_level()
        g.player.magnet_left = MAGNET_SECONDS
        vegetable = self.place_item('lettuce', g.player.position + pygame.Vector2(-180, -120))
        g.food = [vegetable]
        g.collect(self.item('party_pizza'))
        converted = g.food[0]
        self.assertEqual(g.player.magnet_left, MAGNET_SECONDS)
        origin = converted.position.copy()
        g.update(.1)
        self.assertGreater(converted.position.y, origin.y)
        for _ in range(30):
            if converted not in g.food:
                break
            g.update(.1)
        self.assertNotIn(converted, g.food)
        self.assertEqual(g.player.weight, g.config.start + 2*g.config.junk)
        self.assertGreater(g.player.party_left, 0)
        self.assertGreater(g.player.magnet_left, 0)
        party_left = g.player.party_left
        g.collect(self.item('magnet_burger'))
        self.assertEqual(g.player.party_left, party_left)
        self.assertEqual(g.player.magnet_left, MAGNET_SECONDS)
        g.draw()

    def test_party_pause_checkpoint_timeout_and_restart(self):
        g = self.magnet_level()
        g.player.party_left = 6
        g.party_in = 10
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        g.update(20)
        self.assertEqual((g.player.party_left, g.party_in), (6, 10))
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        g.update(.1)
        self.assertAlmostEqual(g.player.party_left, 5.9)
        self.assertAlmostEqual(g.party_in, 9.9)
        self.complete()
        self.assertEqual((g.player.level, g.player.party_left), (3, 0))
        g = self.magnet_level()
        g.player.party_left = 6
        g.remaining = .01
        g.update(.1)
        self.assertEqual((g.state, g.player.level, g.player.party_left),
                         ('level_intro', PARTY_LEVEL, 0))
        self.assertGreaterEqual(g.party_in, 12)
        self.assertLessEqual(g.party_in, 15)
        g.player.party_left = 6
        g.reset()
        self.assertEqual((g.player.level, g.player.party_left), (0, 0))

    def test_party_schedule_and_no_duplicate_pickups(self):
        g = self.g
        for level in range(len(LEVELS)):
            with self.subTest(level=level):
                g.start_level(level)
                g.update(INTRO_SECONDS)
                g.shield_in = g.wave_in = g.magnet_in = 1000
                if level < PARTY_LEVEL:
                    g.update_specials(100)
                    self.assertFalse(any(f.kind == 'party_pizza' for f in g.food))
                    continue
                first = g.party_in
                self.assertGreaterEqual(first, 12)
                self.assertLessEqual(first, 15)
                g.update_specials(first-.01)
                self.assertEqual(g.food, [])
                g.update_specials(.02)
                self.assertEqual([f.kind for f in g.food], ['party_pizza'])
                self.assertGreaterEqual(g.party_in, 18)
                self.assertLessEqual(g.party_in, 22)
                g.party_in = 0
                g.update_specials(0)
                self.assertEqual([f.kind for f in g.food], ['party_pizza'])
                self.assertAlmostEqual(g.party_in, .5)
                g.food.clear()
                g.player.party_left = PARTY_SECONDS
                g.party_in = 0
                g.update_specials(0)
                self.assertEqual(g.food, [])
                self.assertAlmostEqual(g.party_in, .5)
                g.player.party_left = 0
                g.party_in = 0
                g.update_specials(0)
                self.assertEqual([f.kind for f in g.food], ['party_pizza'])

    def test_party_schedule_retries_when_all_entries_are_blocked(self):
        g = self.magnet_level()
        g.food = [self.item(lane=lane) for lane in range(12)]
        g.party_in = 0
        g.update_specials(0)
        self.assertFalse(any(f.kind == 'party_pizza' for f in g.food))
        self.assertAlmostEqual(g.party_in, .5)
        g.food.clear()
        g.update_specials(.25)
        self.assertEqual(g.food, [])
        g.update_specials(.25)
        self.assertEqual([f.kind for f in g.food], ['party_pizza'])
        self.assertGreaterEqual(g.party_in, 18)
        self.assertLessEqual(g.party_in, 22)

    def test_level_four_combines_real_powerup_pickups_and_reaches_victory(self):
        g = self.g
        g.start_level(3)
        g.draw()
        g.update(INTRO_SECONDS)
        g.spawn_in = g.golden_in = g.shield_in = g.wave_in = g.magnet_in = g.party_in = 100
        magnet = self.place_item('magnet_burger', g.player.position)
        g.food = [magnet]
        g.update(.01)
        self.assertNotIn(magnet, g.food)
        self.assertAlmostEqual(g.player.magnet_left, MAGNET_SECONDS)
        self.assertEqual(g.player.weight, LEVELS[3].start + LEVELS[3].junk)
        party = self.place_item('party_pizza', g.player.position)
        vegetable = self.place_item('tomato', g.player.position + pygame.Vector2(-180, -120))
        g.food = [party, vegetable]
        g.update(.01)
        self.assertNotIn(party, g.food)
        self.assertNotIn(vegetable, g.food)
        self.assertAlmostEqual(g.player.party_left, PARTY_SECONDS)
        self.assertGreater(g.player.magnet_left, 0)
        self.assertEqual(g.player.weight, LEVELS[3].start + 2*LEVELS[3].junk)
        converted = g.food[0]
        self.assertNotIsInstance(converted, Obstaculo)
        self.assertIn(converted.kind, ('burger', 'pizza'))
        before = converted.position.copy()
        g.update(.1)
        self.assertGreater(converted.position.y, before.y)
        for _ in range(30):
            if converted not in g.food:
                break
            g.update(.1)
        self.assertNotIn(converted, g.food)
        self.assertEqual(g.player.weight, LEVELS[3].start + 4*LEVELS[3].junk)
        self.assertEqual(g.combo, 0)
        self.assertGreater(g.player.magnet_left, 0)
        self.assertGreater(g.player.party_left, 0)
        g.draw()
        g.player.weight = g.config.target - g.config.junk
        g.food = [self.place_item('burger', g.player.position)]
        g.update(.01)
        self.assertEqual((g.state, g.player.level, g.player.weight), ('exploding', 3, LEVELS[3].target))
        g.update(EXPLOSION_SECONDS)
        self.assertEqual((g.state, g.reason), ('end', 'victory'))
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.assertEqual((g.player.level, g.player.magnet_left, g.player.party_left), (0, 0, 0))

    def test_level_four_retry_resets_both_powerups_and_their_schedules(self):
        g = self.g
        g.start_level(3)
        g.update(INTRO_SECONDS)
        g.player.magnet_left = g.player.party_left = 6
        g.remaining = .01
        g.update(.1)
        self.assertEqual((g.state, g.player.level, g.player.magnet_left, g.player.party_left),
                         ('level_intro', 3, 0, 0))
        self.assertGreaterEqual(g.magnet_in, 4)
        self.assertLessEqual(g.magnet_in, 6)
        self.assertGreaterEqual(g.party_in, 12)
        self.assertLessEqual(g.party_in, 15)

if __name__ == '__main__': unittest.main()
