#!/usr/bin/python

import xbmcgui
from resources.lib.utils import *
from resources.lib.helper import *

class Main:

    def __init__(self):
        self._parse_argv()
        if self.action:
            self.getactions()
        else:
            xbmcgui.Dialog().ok('Error', 'This is a tool to provide features to a skin and requires skin integration.')

    def _parse_argv(self):
        args = sys.argv
        self.action = []
        self.params = {}
        name = ""
        for arg in args:
            if arg == 'script.bingie.helper':
                continue
            if arg.startswith('action='):
                self.action.append(arg[7:])
            elif name and "=" not in arg:
                # a comma between quotes inside a title: kodi has cut the title there
                self.params[name] = (self.params[name] + ", " + arg.strip()).strip('"')
            elif "=" in arg:
                name, _, value = arg.partition("=")
                name = name.lower()
                self.params[name] = value.strip()

    def getactions(self):
        action_inventory = {'ismylist': ismylist,
                            'togglemylist': togglemylist,
                            'ratetitle': ratetitle,
                            'gettvshowid': gettvshowid,
                            'playtrailer': playtrailer}
        for action in self.action:
            action_inventory[action](self.params)

if __name__ == "__main__":
    Main()
