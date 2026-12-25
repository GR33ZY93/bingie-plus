#!/usr/bin/python
# -*- coding: utf-8 -*-

import os, sys
from operator import itemgetter
import xbmc
from widgetshelper import kodi_constants
from resources.lib.utils import create_main_entry

class Episodes(object):
    ''' all episode widgets provided by the script '''
    options = {}
    kodidb = None
    addon = None

    def __init__(self, addon, widgetshelper, options):
        ''' Initialization '''
        self.addon = addon
        self.widgetshelper = widgetshelper
        options["next_inprogress_only"] = self.addon.getSetting("nextup_inprogressonly") == "true"
        options["episodes_enable_specials"] = self.addon.getSetting("episodes_enable_specials") == "true"
        options["group_episodes"] = self.addon.getSetting("episodes_grouping") == "true"
        self.options = options

    def listing(self):
        ''' main listing with all our episode nodes '''
        icon = "DefaultTvShows.png"
        all_items = [
            (self.addon.getLocalizedString(32013), "inprogress&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32000), "nextepisode&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32020), "recent&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32007), "recommended&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32008), "inprogressandrecommended&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32027), "inprogressandrandom&mediatype=episodes", icon),
            (self.addon.getLocalizedString(32006), "random&mediatype=episodes", icon)
        ]
        return self.widgetshelper.process_method_on_list(create_main_entry, all_items)

    def recommended(self):
        ''' get recommended episodes - library episodes with score higher than 7 '''
        filters = [kodi_constants.FILTER_RATING]
        if self.options["hide_watched"]:
            filters.append(kodi_constants.FILTER_UNWATCHED)
        return self.widgetshelper.kodidb.episodes(sort=kodi_constants.SORT_RATING, filters=filters,
                                                  limits=(0, self.options["limit"]))

    def recent(self):
        ''' get recently added episodes '''
        tvshow_episodes = {}
        total_count = 0
        unique_count = 0
        filters = []
        if self.options["hide_watched"]:
            filters.append(kodi_constants.FILTER_UNWATCHED)
        if self.options.get("tag"):
            filters.append({"operator": "contains", "field": "tag", "value": self.options["tag"]})
        if self.options.get("path"):
            filters.append({"operator": "startswith", "field": "path", "value": self.options["path"]})
        while unique_count < self.options["limit"] and \
                total_count < self.options["limit"] * kodi_constants.MAX_RECENT_PAGES:
            recent_episodes = self.widgetshelper.kodidb.episodes(
                sort=kodi_constants.SORT_DATEADDED, filters=filters, limits=(
                    total_count, self.options["limit"] + total_count))
            if not self.options["group_episodes"]:
                # grouping is not enabled, just return the result
                return recent_episodes

            if len(recent_episodes) < self.options["limit"]:
                # break the loop if there are no more episodes
                unique_count = self.options["limit"]

            # if multiple episodes for the same show with same addition date, we combine them into one
            # to do that we build a dict with recent episodes for all episodes of the same season added on the same date
            for episode in recent_episodes:
                total_count += 1
                unique_key = "%s-%s-%s" % (episode["tvshowid"], episode["dateadded"].split(" ")[0], episode["season"])
                if unique_key not in tvshow_episodes:
                    tvshow_episodes[unique_key] = []
                    unique_count += 1
                tvshow_episodes[unique_key].append(episode)

        # create our entries and return the result sorted by dateadded
        all_items = self.widgetshelper.process_method_on_list(self.create_grouped_entry, tvshow_episodes.values())
        return sorted(all_items, key=itemgetter("dateadded"), reverse=True)[:self.options["limit"]]

    def random(self):
        ''' get random episodes '''
        filters = []
        if self.options["hide_watched"]:
            filters.append(kodi_constants.FILTER_UNWATCHED)
        if self.options.get("tag"):
            filters.append({"operator": "contains", "field": "tag", "value": self.options["tag"]})
        if self.options.get("path"):
            filters.append({"operator": "startswith", "field": "path", "value": self.options["path"]})
        return self.widgetshelper.kodidb.episodes(sort=kodi_constants.SORT_RANDOM, filters=filters,
                                                  limits=(0, self.options["limit"]))

    def inprogress(self):
        ''' get in progress episodes '''
        filters = [kodi_constants.FILTER_INPROGRESS]
        if self.options.get("tag"):
            filters.append({"operator": "contains", "field": "tag", "value": self.options["tag"]})
        if self.options.get("path"):
            filters.append({"operator": "startswith", "field": "path", "value": self.options["path"]})
        return self.widgetshelper.kodidb.episodes(sort=kodi_constants.SORT_LASTPLAYED, filters=filters,
                                                  limits=(0, self.options["limit"]))

    def inprogressandrecommended(self):
        ''' get recommended AND in progress episodes '''
        all_items = self.inprogress()
        all_ids = [item["episodeid"] for item in all_items]
        for item in self.recommended():
            if item["episodeid"] not in all_ids:
                all_items.append(item)
        return all_items[:self.options["limit"]]

    def inprogressandrandom(self):
        ''' get recommended AND random episodes '''
        all_items = self.inprogress()
        all_ids = [item["episodeid"] for item in all_items]
        for item in self.random():
            if item["episodeid"] not in all_ids:
                all_items.append(item)
        return all_items[:self.options["limit"]]

    def nextepisode(self):
        ''' get next episode '''
        filters = [kodi_constants.FILTER_UNWATCHED]
        if self.options["next_inprogress_only"]:
            filters = [kodi_constants.FILTER_INPROGRESS]
        if self.options.get("tag"):
            filters.append({"operator": "contains", "field": "tag", "value": self.options["tag"]})
        if self.options.get("path"):
            filters.append({"operator": "startswith", "field": "path", "value": self.options["path"]})
        # First we get a list of all the inprogress/unwatched TV shows ordered by lastplayed
        all_shows = self.widgetshelper.kodidb.tvshows(sort=kodi_constants.SORT_LASTPLAYED, filters=filters,
                                                      limits=(0, self.options["limit"]))
        if not all_shows:
            return []
        # then all the episodes of these shows in one request, with only the fields needed to choose
        filters = [{"operator": "is", "field": "tvshow", "value": [d["title"] for d in all_shows]}]
        if not self.options["episodes_enable_specials"]:
            filters.append({"field": "season", "operator": "greaterthan", "value": "0"})
        show_episodes = dict((d["tvshowid"], []) for d in all_shows)
        for episode in self.widgetshelper.kodidb.episodes(sort=kodi_constants.SORT_EPISODE, filters=filters,
                                                          fields=["tvshowid", "season", "playcount", "lastplayed"]):
            if episode["tvshowid"] in show_episodes:
                show_episodes[episode["tvshowid"]].append(episode)
        return self.widgetshelper.process_method_on_list(self.get_next_episode_for_show, show_episodes.values())

    def get_next_episode_for_show(self, episodes):
        '''
        get last played watched episode in the (sorted) episodes of a show,
        return next unwatched episode after that,
        unless nothing after that, then return first episode
        '''
        last_index, last_season, last_played = -1, -1, ""
        for index, episode in enumerate(episodes):
            if episode["playcount"] > 0 and episode["lastplayed"] >= last_played:
                last_index, last_season, last_played = index, episode["season"], episode["lastplayed"]
        # the next episodes first, then all episodes (e.g. when no unwatched episode is left after the last one)
        next_episodes = [d for d in episodes[last_index + 1:] if d["season"] >= last_season]
        for episode in next_episodes + episodes:
            if episode["playcount"] < 1:
                # return full details for our episode
                return self.widgetshelper.kodidb.episode(episode["episodeid"])
        return None

    @staticmethod
    def create_grouped_entry(tvshow_episodes):
        ''' helper for grouped episodes '''
        firstepisode = tvshow_episodes[0]
        if len(tvshow_episodes) > 1:
            # add as season entry if there were multiple episodes for the same show
            # use first episode as reference to keep the correct sorting order
            unwatched = len([d for d in tvshow_episodes if not d["playcount"]])
            item = dict(firstepisode)
            for key in ["episodeid", "resume", "runtime", "streamdetails"]:
                # details of the episode, not of the season
                item.pop(key, None)
            item["type"] = "season"
            item["label"] = "%s %s" % (xbmc.getLocalizedString(20373), firstepisode["season"])
            item["title"] = item["label"]
            item["file"] = "videodb://tvshows/titles/%s/%s/" % (firstepisode["tvshowid"], firstepisode["season"])
            item["isFolder"] = True
            item["icon"] = "DefaultTVShows.png"
            item["episode"] = len(tvshow_episodes)
            item["playcount"] = 0 if unwatched else 1
            item["plot"] = u"[B]%s[/B] • %s %s[CR]%s: %s"\
                % (item["label"], len(tvshow_episodes), xbmc.getLocalizedString(20387),
                   xbmc.getLocalizedString(570), firstepisode["dateadded"].split(" ")[0])
            item["extraproperties"] = {"UnWatchedEpisodes": "%s" % unwatched}
            return item
        # just add the single item
        return firstepisode
