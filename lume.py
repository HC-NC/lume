import argparse
import json
import os
import sys
import rasterio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

STRINGS = None

def load_config():
	defaults = {'lang': 'en'}
	
	if os.path.exists(CONFIG_FILE):
		try:
			with open(CONFIG_FILE, 'r') as f:
				defaults.update(json.load(f))
		except: pass
	return defaults

def save_config(conf):
	with open(CONFIG_FILE, 'w') as f:
		json.dump(conf, f, indent=4)

def get_localizer(lang):
	"""Загружает файл локализации на основе выбранного языка."""
	# Определяем путь к папке со скриптом
	locale_path = os.path.join(BASE_DIR, "locales", f"{lang}.json")
	
	# Резервный путь (английский), если выбранный язык не найден
	fallback_path = os.path.join(BASE_DIR, "locales", "en.json")
	
	target_path = locale_path if os.path.exists(locale_path) else fallback_path
	
	try:
		with open(target_path, "r", encoding="utf-8") as f:
			return json.load(f)
	except FileNotFoundError:
		# Если даже английского нет, выдаем критическую ошибку
		print("Critical Error: Localization files not found in 'locales/' folder.")
		sys.exit(1)

class LumeApp:
	def __init__(self):
		self.__conf = load_config()
		self.__loc_txt = get_localizer(conf.get('lang', 'en'))

		self.__parser = argparse.ArgumentParser(
			prog="lume",
			description=self.__loc_txt.get('desk', 'desk'),
			formatter_class=argparse.ArgumentDefaultsHelpFormatter
		)

		self.__parser.add_argument("-v", "--version", action="version", version="lume 0.1.0")
		subparser = self.__parser.add_subparsers(dest="command")

		fs = subparser.add_parser('fast', help=self.__loc_txt.get('h_fast', 'h_fast'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		fs.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		fs.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		ln = subparser.add_parser('line', help=self.__loc_txt.get('h_line', 'h_line'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		ln.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		ln.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		ng = subparser.add_parser('neg', help=self.__loc_txt.get('h_neg', 'h_neg'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		ng.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		ng.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		lg = subparser.add_parser('log', help=self.__loc_txt.get('h_log', 'h_log'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		lg.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		lg.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		pw = subparser.add_parser('pow', help=self.__loc_txt.get('h_pow', 'h_pow'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		pw.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		pw.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		xp = subparser.add_parser('exp', help=self.__loc_txt.get('h_exp', 'h_exp'), formatter_class=argparse.ArgumentDefaultsHelpFormatter)
		xp.add_argument('input', help=self.__loc_txt.get('h_input', 'h_input'))
		xp.add_argument('-o', '--output', defaults='', help=self.__loc_txt.get('h_out', 'h_out'))

		cf = subparser.add_parser('config')
		cf.add_argument('-l', '--lang', choices=get_langs(), help=self.__loc_txt.get('h_lang', 'h_lang'))

		
		
	def run(self):
		args = self.__parser.parse_args()

if __name__ == '__main__':
	LumeApp().run()