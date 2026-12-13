#!/usr/bin/env python3
"""result_game_node: shows the final summary (username + score)."""

import rospy
from game_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import GetUserScore
from std_msgs.msg import Int64


class ResultGameNode:
    """Collects the user profile and the final score and prints a summary."""

    def __init__(self):
        rospy.init_node('result_game_node')
        self.user = None
        self.score = None
        self.summary_shown = False
        self.user_score = rospy.ServiceProxy('/user_score', GetUserScore)
        self.user_sub = rospy.Subscriber('/user_information', GameUserMsg, self.user_callback)
        self.result_sub = rospy.Subscriber('/result_information', Int64, self.result_callback)
        rospy.loginfo("result_game_node started, waiting for user data and final score.")

    def user_callback(self, msg):
        self.user = msg
        rospy.loginfo("User information received: %s", msg.username)
        self.try_show_summary()

    def result_callback(self, msg):
        self.score = msg.data
        rospy.loginfo("Final score received: %d", self.score)
        self.try_show_summary()

    def try_show_summary(self):
        if self.user is None or self.score is None or self.summary_shown:
            return
        self.summary_shown = True
        text = "GAME OVER - Player: %s | Final score: %d" % (self.user.username, self.score)
        rospy.loginfo(text)
        print("\n" + "=" * len(text) + "\n" + text + "\n" + "=" * len(text))
        try:
            response = self.user_score(self.user.username)
        except rospy.ServiceException as error:
            rospy.logwarn("Could not retrieve the percentage score: %s", error)
            return
        rospy.loginfo("Percentage score for %s: %d%%", self.user.username, response.score)

    def run(self):
        rospy.spin()


if __name__ == '__main__':
    try:
        ResultGameNode().run()
    except rospy.ROSInterruptException:
        pass
