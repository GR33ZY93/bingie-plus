#!/usr/bin/python
# coding: utf8

import xbmc
import xbmcgui
import xbmcvfs
import os
import simplejson as json
from resources.lib.helper import *

RESET_VALUE = '0'
THUMBSUP_VALUE_SETTING_ID = 'ThumbsUpRateValue'
THUMBSDOWN_VALUE_SETTING_ID = 'ThumbsDownRateValue'
NEW_TAG = 'mylist'


def ismylist(params):
    # gets item DBID and DBType (str)
    item_id = xbmc.getInfoLabel('ListItem.DBID')
    item_type = xbmc.getInfoLabel('ListItem.DBType')

    if item_id and item_type:
        # prepare get tag query
        item_tags = {'jsonrpc': '2.0', 'id': 'IsInMyList',
                    'method': 'VideoLibrary.Get' + item_type + 'Details',
                    'params': {item_type + 'id': int(item_id),
                               'properties': ['tag']}}
        # get item tags
        item_tags = json.loads(xbmc.executeJSONRPC(json.dumps(item_tags)))
        if 'result' in item_tags:
            # extract tags to list
            item_tags = item_tags['result'][item_type + 'details']['tag']

            # if in my list -> set window property to the item id
            # otherwise "0", which is never a DBID, because ListItem.Tag may be outdated
            xbmcgui.Window(10000).setProperty("IsInMyList", item_id if NEW_TAG in item_tags else "0")

def togglemylist(params):
    # gets item DBID and DBType (str)
    item_id = xbmc.getInfoLabel('ListItem.DBID')
    item_type = xbmc.getInfoLabel('ListItem.DBType')

    if item_id and item_type:
        # prepare get tag query
        item_tags = {'jsonrpc': '2.0', 'id': 'TagMyList',
                    'method': 'VideoLibrary.Get' + item_type + 'Details',
                    'params': {item_type + 'id': int(item_id),
                               'properties': ['tag']}}
        # get item tags
        item_tags = json.loads(xbmc.executeJSONRPC(json.dumps(item_tags)))
        if 'result' in item_tags:
            # extract tags to list
            item_tags = item_tags['result'][item_type + 'details']['tag']

            # remove NEW_TAG
            if NEW_TAG in item_tags:
                item_tags.remove(NEW_TAG)
                in_mylist = "0"

            # NEW_TAG not in list - let's add it
            else:
                item_tags.append(NEW_TAG)
                in_mylist = item_id

            # prepare set tag query
            json_query = {'jsonrpc': '2.0', 'id': 'TagMyList',
                         'method': 'VideoLibrary.Set' + item_type + 'Details',
                         'params': {item_type + 'id': int(item_id),
                                    'tag': item_tags}}
            # submit json query, the button only changes if the tag has been saved
            if 'error' not in json.loads(xbmc.executeJSONRPC(json.dumps(json_query))):
                xbmcgui.Window(10000).setProperty("IsInMyList", in_mylist)

def ratetitle(params):
    action = params.get("rateaction")
    action_dict = {'like': xbmc.getInfoLabel("Skin.String(%s)" % THUMBSUP_VALUE_SETTING_ID),
                   'dislike': xbmc.getInfoLabel("Skin.String(%s)" % THUMBSDOWN_VALUE_SETTING_ID),
                   'reset': RESET_VALUE}

    if action in action_dict:
        # gets item DBID and DBType (str)
        item_id = xbmc.getInfoLabel('ListItem.DBID')
        item_type = xbmc.getInfoLabel('ListItem.DBType')

        # the rate values are skin strings: they can be empty or not numeric
        try:
            rating = int(action_dict[action])
        except ValueError:
            log('Invalid rate value: %s' % action_dict[action])
            return

        if item_id and item_type:
            # prepare json query
            json_query = {'jsonrpc': '2.0', 'id': 'RateTitle',
                         'method': 'VideoLibrary.Set' + item_type + 'Details',
                         'params': {item_type + 'id': int(item_id),
                                    'userrating': rating}}

            # submit json query
            if 'error' not in json.loads(xbmc.executeJSONRPC(json.dumps(json_query))):
                xbmcgui.Window(10000).setProperty("RateTitle", item_id)
                xbmcgui.Window(10000).setProperty("RateTitle.Action", action)

def gettvshowid(params):
    """extracts tvshowid from kodidb"""
    try:
        episode_query = json_call('VideoLibrary.GetEpisodeDetails',
                                  properties=['tvshowid'],
                                  params={'episodeid': int(params.get('dbid'))})
        tvshow_id = str(episode_query['result']['episodedetails']['tvshowid'])
        output = params.get("output", "ListItem.TVShowID")
        xbmcgui.Window(10000).setProperty(output, tvshow_id)
    except Exception:
        log('Could not get the TV show ID')
        return

def playtrailer(params):
    """auto play first youtube trailer windowed/fullscreen, tvshows local grab integrated
            (will later seperate methods)"""
    win = xbmcgui.Window(10000)
    title = ("%s %s" % (params.get("title", ""), params.get("year", ""))).strip()
    # the lock is set before the search and holds the title: another title must not wait for this search
    busy = title or "traileractionbusy"
    if win.getProperty("traileractionbusy") != busy:
        win.setProperty("traileractionbusy", busy)
        try:
            trailer_mode = params.get("mode", "windowed").replace("auto_", "")
            local = params.get("local", "") == "true"
            allow_local_tv_show = params.get("tvshow", "") == "true"
            item_control_id = params.get("control", "System.CurrentControlID")
            allow_youtube = params.get("youtube", "true") == "true"
            list_item_title = xbmc.getInfoLabel("ListItem.Title")
            local_language = ""
            if local:
                local_language = " " + xbmc.getInfoLabel("System.Language")
            li_trailer = ""

            if allow_local_tv_show:
                item_path = xbmc.getInfoLabel(
                    'Container({}).ListItem().Path'.format(xbmc.getInfoLabel('%s' % item_control_id)))
                if not item_path:
                    item_path = xbmc.getInfoLabel(
                        'Container({}).ListItem.Property(originalpath)'.format(
                            xbmc.getInfoLabel('%s' % item_control_id)))
                folder_name = xbmc.getInfoLabel(
                    'Container({}).ListItem().FolderName'.format(xbmc.getInfoLabel('%s' % item_control_id)))
                # a list made by an add-on holds no trailer file, and listing it would run the add-on
                if item_path and not item_path.startswith("plugin://"):
                    dirs, files = xbmcvfs.listdir(item_path)
                    for filename in files:
                        folder_name_trailer = folder_name.lower() + "-trailer"
                        file_name_noext = os.path.splitext(filename)[0].lower()
                        if file_name_noext.endswith("-trailer") and \
                                (file_name_noext == "tvshow-trailer" or file_name_noext == folder_name_trailer):
                            li_trailer = os.path.join(item_path, filename)

            if not li_trailer and title and allow_youtube \
                    and not visible("Container.Scrolling | Container.OnNext"
                                              " | Container.OnPrevious | Player.HasVideo"):
                tvshow_str = ""
                if allow_local_tv_show:
                    tvshow_str = " tv show"
                li_trailer = get_first_youtube_video("%s%s%s trailer" % (title, tvshow_str, local_language))

            if li_trailer and not visible("Container.Scrolling | Container.OnNext "
                                                    "| Container.OnPrevious | Player.HasVideo") \
                    and list_item_title == xbmc.getInfoLabel("ListItem.Title"):
                if trailer_mode == "fullscreen" or trailer_mode == "background":
                    xbmc.executebuiltin('PlayMedia("%s")' % li_trailer)
                else:
                    xbmc.executebuiltin('PlayMedia("%s",1)' % li_trailer)
                xbmcgui.Window(10000).setProperty("TrailerPlaying", trailer_mode)
        finally:
            if win.getProperty("traileractionbusy") == busy:
                win.clearProperty("traileractionbusy")
