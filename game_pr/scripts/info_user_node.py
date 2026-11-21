#!/usr/bin/env python3
"""info_user_node: asks the player for their data and publishes it (latched)."""

import rospy
from game_msgs.msg import GameUserMsg


class InfoUserNode:
    """Collects and validates the user profile and publishes it on /user_information."""

    def __init__(self):
        rospy.init_node('info_user_node')
        self.name = ''
        self.username = ''
        self.age = 0
        self.user_msg = None
        self.pub = rospy.Publisher('/user_information', GameUserMsg, queue_size=1, latch=True)
        rospy.loginfo("info_user_node started.")

    def ask_text(self, prompt):
        """Ask until a non-empty string is entered."""
        while not rospy.is_shutdown():
            value = input(prompt).strip()
            if value:
                return value
            print("The value cannot be empty.")
        raise KeyboardInterrupt

    def ask_age(self):
        """Ask until a positive integer is entered."""
        while not rospy.is_shutdown():
            raw = input("Age: ").strip()
            try:
                value = int(raw)
            except ValueError:
                print("Age must be an integer number.")
                continue
            if value > 0:
                return value
            print("Age must be a positive number.")
        raise KeyboardInterrupt

    def collect_user_data(self):
        self.name = self.ask_text("Full name: ")
        self.username = self.ask_text("Username: ")
        self.age = self.ask_age()
        rospy.loginfo("User data received: name='%s', username='%s', age=%d",
                      self.name, self.username, self.age)

    def publish_user_data(self):
        self.user_msg = GameUserMsg(name=self.name, username=self.username, age=self.age)
        self.pub.publish(self.user_msg)
        rospy.loginfo("User information published on /user_information (latched).")

    def run(self):
        try:
            self.collect_user_data()
        except (KeyboardInterrupt, EOFError):
            rospy.logwarn("User data input interrupted.")
            return
        self.publish_user_data()
        rospy.spin()


if __name__ == '__main__':
    try:
        InfoUserNode().run()
    except rospy.ROSInterruptException:
        pass
