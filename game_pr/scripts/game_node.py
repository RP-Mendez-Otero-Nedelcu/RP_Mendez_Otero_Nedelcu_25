#!/usr/bin/env python3
"""game_node: STUB of the game. Part 2 plugs the real game logic into the three phases."""

import rospy
from game_msgs.msg import GameUserMsg
from std_msgs.msg import Int64, String


class GameNode:
    """Game node with Welcome / Game / Final phases (mock behavior for now)."""

    MOCK_TARGET_MOVES = 5  # mock only: moves needed to end the game

    def __init__(self):
        rospy.init_node('game_node')
        self.user = None
        self.last_key = None
        self.pending_keys = []
        self.moves = 0
        self.score = 0
        self.state = 'WAITING_USER'
        self.user_sub = rospy.Subscriber('/user_information', GameUserMsg, self.user_callback)
        self.key_sub = rospy.Subscriber('/keyboard_control', String, self.key_callback)
        self.result_pub = rospy.Publisher('/result_information', Int64, queue_size=1, latch=True)
        rospy.loginfo("game_node started, waiting for user information.")

    def user_callback(self, msg):
        self.user = msg
        rospy.loginfo("User information received: %s (%s), age %d", msg.name, msg.username, msg.age)

    def key_callback(self, msg):
        self.last_key = msg.data
        self.pending_keys.append(msg.data)
        rospy.loginfo("Key received: %s", msg.data)

    def welcome_phase(self):
        """Welcome phase.

        TODO (Teammate 2): port the original 'welcome' state of game.py here
        (welcome screen / intro; leave when any key is pressed).
        """
        rospy.loginfo("Welcome phase started.")
        # Mock: wait for the first key press.
        while not rospy.is_shutdown() and not self.pending_keys:
            rospy.sleep(0.05)
        self.pending_keys.clear()

    def game_phase(self):
        """Game phase.

        TODO (Teammate 2): port the gameplay loop of game.py here (levels, spawning,
        collisions, lives), consuming self.pending_keys (UP/DOWN/LEFT/RIGHT/SPACE/PAUSE)
        and updating self.score. Return when the game ends.
        """
        rospy.loginfo("Game phase started.")
        # Mock: each movement key adds 10 points; the game ends after MOCK_TARGET_MOVES moves.
        while not rospy.is_shutdown() and self.moves < self.MOCK_TARGET_MOVES:
            if self.pending_keys:
                key = self.pending_keys.pop(0)
                if key in ('UP', 'DOWN', 'LEFT', 'RIGHT'):
                    self.moves += 1
                    self.score += 10
                    rospy.loginfo("Mock move %d/%d (%s), score=%d",
                                  self.moves, self.MOCK_TARGET_MOVES, key, self.score)
            rospy.sleep(0.02)

    def final_phase(self):
        """Final phase.

        TODO (Teammate 2): show the original end/graduation screen and compute the final
        score from the real game state, then publish it.
        """
        rospy.loginfo("Final phase reached, calculating score.")
        self.result_pub.publish(Int64(data=self.score))
        rospy.loginfo("Final score %d published on /result_information.", self.score)

    def run(self):
        while not rospy.is_shutdown() and self.user is None:
            rospy.sleep(0.1)
        if rospy.is_shutdown():
            return
        self.welcome_phase()
        if rospy.is_shutdown():
            return
        self.game_phase()
        if rospy.is_shutdown():
            return
        self.final_phase()
        rospy.spin()


if __name__ == '__main__':
    try:
        GameNode().run()
    except rospy.ROSInterruptException:
        pass
