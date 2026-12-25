#!/usr/bin/python
# -*- coding: utf-8 -*-

import os, sys
import xbmcgui
import xbmc
import xbmcvfs
import xbmcaddon
import sys
import traceback
from traceback import format_exc
from urllib.parse import unquote
import unicodedata
import xml.etree.ElementTree as ET

try:
    import simplejson as json
except Exception:
    import json


ADDON_ID = "script.bingie.widgets"
KODI_LANGUAGE = xbmc.getLanguage(xbmc.ISO_639_1)
if not KODI_LANGUAGE:
    KODI_LANGUAGE = "en"
KODI_VERSION = int(xbmc.getInfoLabel("System.BuildVersion").split(".")[0])

FORCE_DEBUG_LOG = False
try:
    ADDON = xbmcaddon.Addon(ADDON_ID)
    FORCE_DEBUG_LOG = ADDON.getSetting('debug_log') == 'true'
    del ADDON
except Exception:
    pass

def log_msg(msg, loglevel=xbmc.LOGDEBUG):
    ''' log message to kodi logfile '''
    if loglevel == xbmc.LOGDEBUG and FORCE_DEBUG_LOG:
        loglevel = xbmc.LOGINFO
    xbmc.log("%s --> %s" % (ADDON_ID, msg), level=loglevel)

def log_exception(modulename, exceptiondetails):
    ''' helper to properly log an exception '''
    exc_type, exc_value, exc_traceback = sys.exc_info()
    lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
    log_msg("Exception details: Type: %s Value: %s Traceback: %s" % (exc_type.__name__, exc_value, ''.join(line for line in lines)), xbmc.LOGWARNING)
    log_msg("Exception in %s ! --> %s" % (modulename, exceptiondetails), xbmc.LOGERROR)

def try_encode(text, encoding="utf-8"):
    ''' helper to encode a string to utf-8 '''
    try:
        return text
    except Exception:
        return text

def try_decode(text, encoding="utf-8"):
    ''' helper to decode a string to unicode '''
    try:
        return text
    except Exception:
        return text

def process_method_on_list(method_to_run, items):
    ''' helper method that processes a method on each listitem with pooling if the system supports it '''
    all_items = []
    if items is not None:
        for item in list(items):
            try:
                all_items.append(method_to_run(item))
            except Exception:
                log_msg(format_exc(), xbmc.LOGWARNING)
        all_items = list(filter(None, all_items))
    return all_items

def get_clean_image(image):
    ''' helper to strip all kodi tags/formatting of an image path/url '''
    if not image:
        return ""
    if image and "image://" in image:
        image = image.replace("image://", "")
        image = unquote(image)
        if image.endswith("/"):
            image = image[:-1]
    return image

def try_parse_int(string):
    ''' helper to parse int from string without erroring on empty or misformed string '''
    try:
        return int(string)
    except Exception:
        return 0

def extend_dict(org_dict, new_dict, allow_overwrite=None):
    ''' Create a new dictionary with a's properties extended by b,
    without overwriting existing values. '''
    if not new_dict:
        return org_dict
    if not org_dict:
        return new_dict
    if sys.version_info.major == 3:
        for key, value in new_dict.items():
            if value:
                if not org_dict.get(key):
                    # orginal dict doesn't has this key (or no value), just overwrite
                    org_dict[key] = value
                else:
                    # original dict already has this key, append results
                    if isinstance(value, list):
                        # make sure that our original value also is a list
                        if isinstance(org_dict[key], list):
                            for item in value:
                                if item not in org_dict[key]:
                                    org_dict[key].append(item)
                        # previous value was str, combine both in list
                        elif isinstance(org_dict[key], str):
                            org_dict[key] = org_dict[key].split(" / ")
                            for item in value:
                                if item not in org_dict[key]:
                                    org_dict[key].append(item)
                    elif isinstance(value, dict):
                        org_dict[key] = extend_dict(org_dict[key], value, allow_overwrite)
                    elif allow_overwrite and key in allow_overwrite:
                        # value may be overwritten
                        org_dict[key] = value
                    else:
                        # conflict, leave alone
                        pass
    return org_dict
    