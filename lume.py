import argparse
import json
import os
import sys
import rasterio
import numpy as np
import matplotlib.pyplot as plt
from multiprocessing import Pool, cpu_count, freeze_support
from tqdm import tqdm

VERSION = "0.5.0"

# Отключаем стандартную горячую клавишу 's' в matplotlib, чтобы она не конфликтовала с нашим сохранением
if 's' in plt.rcParams['keymap.save']:
    plt.rcParams['keymap.save'].remove('s')

def resource_path(relative_path):
    """Определяет путь к ресурсам для корректной работы PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if hasattr(sys, 'frozen') else __file__))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

def load_config():
    defaults = {
        'lang': 'en',
        'fast_cmd': 'log',
        'fast_params': {'base': 10.0, 'auto': False}
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                defaults.update(json.load(f))
        except: pass
    return defaults

def save_config(conf):
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(conf, f, indent=4, ensure_ascii=False)
    except Exception: pass

def get_langs():
    locales_dir = resource_path("locales")
    if not os.path.exists(locales_dir): return ['en']
    return [f.split('.')[0] for f in os.listdir(locales_dir) if f.endswith('.json')]

# --- Математическое ядро ---

def apply_transform(data, method, params):
    """Применяет выбранное математическое преобразование к каналу изображения."""
    data = data.astype(np.float32)
    
    # Автоматическая нормализация (Contrast Stretching)
    if params.get('auto'):
        p2, p98 = np.percentile(data, (2, 98))
        data = np.clip((data - p2) * (255.0 / (p98 - p2 + 1e-5)), 0, 255)

    if method == 'neg':
        return 255 - data
    elif method == 'log':
        base = params.get('base', 10.0)
        max_val = np.max(data)
        c = 255 / (np.log(1 + max_val) / np.log(base)) if max_val > 0 else 1
        return c * (np.log(1 + data) / np.log(base))
    elif method == 'pow':
        gamma = params.get('gamma', 1.0)
        return 255 * (data / 255) ** gamma
    elif method == 'exp':
        alpha = params.get('alpha', 0.01)
        return 255 * (np.exp(alpha * data) - 1) / (np.exp(alpha * 255) - 1)
    elif method == 'line':
        alpha = params.get('alpha', 1.0)
        beta = params.get('beta', 0.0)
        return np.clip(alpha * data + beta, 0, 255)
    return data

def save_image_logic(input_path, output_path, method, params):
    """Открывает, обрабатывает и сохраняет файл, игнорируя метаданные привязки."""
    try:
        # GDAL_PAM_ENABLED='NO' предотвращает создание .aux.xml файлов
        with rasterio.Env(GDAL_PAM_ENABLED='NO'):
            with rasterio.open(input_path) as src:
                profile = src.profile.copy()
                # Удаляем данные о привязке, чтобы избежать ошибок и лишних файлов
                profile.update(crs=None, transform=None, nodata=None)
                
                data = src.read()
                processed = np.zeros_like(data)
                for i in range(src.count):
                    processed[i] = apply_transform(data[i], method, params)
                
                with rasterio.open(output_path, 'w', **profile) as dst:
                    dst.write(processed.astype(profile['dtype']))
        return True, output_path
    except Exception as e:
        return False, str(e)

def process_worker(task_data):
    """Воркер для многопроцессорной обработки с прогресс-баром."""
    input_path, output_path, method, params, pos = task_data
    try:
        with rasterio.open(input_path) as src:
            pbar = tqdm(total=src.count, desc=f"-> {os.path.basename(input_path)[:15]}", 
                        position=pos, leave=False, bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}')
            res, msg = save_image_logic(input_path, output_path, method, params)
            pbar.update(src.count)
            pbar.close()
            return res, msg
    except Exception as e:
        return False, str(e)

class LumeApp:
    def __init__(self):
        self.__conf = load_config()
        self.__loc_txt = self.__get_localizer(self.__conf.get('lang', 'en'))
        self.__parser = argparse.ArgumentParser(
            prog="lume",
            description=self.__loc_txt['desc'],
            formatter_class=argparse.ArgumentDefaultsHelpFormatter
        )
        self.__setup_args()

    def __get_localizer(self, lang):
        loc_dir = resource_path("locales")
        path = os.path.join(loc_dir, f"{lang}.json")
        if not os.path.exists(path):
            path = os.path.join(loc_dir, "en.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            print("Localization error: files missing.")
            sys.exit(1)

    def __setup_args(self):
        self.__parser.add_argument('-v', '--version', action='version', version=f"lume {VERSION}")
        subparsers = self.__parser.add_subparsers(dest="command")

        def add_common(p):
            p.add_argument('input', nargs='+', help=self.__loc_txt['h_input'])
            p.add_argument('-o', '--output', help=self.__loc_txt['h_out'])
            p.add_argument('-p', '--preview', action='store_true', help=self.__loc_txt['h_prev'])
            p.add_argument('-a', '--auto', action='store_true', help=self.__loc_txt['h_auto'])
            p.add_argument('-s', '--save', action='store_true', help=self.__loc_txt['h_save_conf'])

        # Команды
        add_common(subparsers.add_parser('fast', help=self.__loc_txt['h_fast']))
        
        line = subparsers.add_parser('line', help=self.__loc_txt['h_line'])
        add_common(line)
        line.add_argument('--alpha', type=float, default=1.2, help=self.__loc_txt['h_p_alpha'])
        line.add_argument('--beta', type=float, default=10.0, help=self.__loc_txt['h_p_beta'])

        add_common(subparsers.add_parser('neg', help=self.__loc_txt['h_neg']))
        
        log = subparsers.add_parser('log', help=self.__loc_txt['h_log'])
        add_common(log)
        log.add_argument('--base', type=float, default=10.0, help=self.__loc_txt['h_p_base'])

        pw = subparsers.add_parser('pow', help=self.__loc_txt['h_pow'])
        add_common(pw)
        pw.add_argument('--gamma', type=float, default=1.5, help=self.__loc_txt['h_p_gamma'])

        ex = subparsers.add_parser('exp', help=self.__loc_txt['h_exp'])
        add_common(ex)
        ex.add_argument('--alpha', type=float, default=0.01, help=self.__loc_txt['h_p_exp_s'])

        view = subparsers.add_parser('view', help=self.__loc_txt['h_view'])
        view.add_argument('input', nargs='+', help=self.__loc_txt['h_input'])

        cf = subparsers.add_parser('config', help=self.__loc_txt['h_conf'])
        cf.add_argument('-l', '--lang', choices=get_langs(), help=self.__loc_txt['h_lang'])

    def show_viewer(self, file_list, method, params, manual_output=None):
        """Интерактивное окно просмотра с навигацией и сохранением."""
        idx = [0]
        fig, ax = plt.subplots(figsize=(10, 7))
        plt.subplots_adjust(bottom=0.2)

        def update_plot():
            ax.clear()
            path = file_list[idx[0]]
            if not os.path.exists(path): return
            
            with rasterio.open(path) as src:
                ch = [1, 2, 3] if src.count >= 3 else [1]
                data = src.read(ch)
                
                if method != 'none':
                    proc = np.zeros_like(data, dtype=np.float32)
                    for i in range(len(ch)):
                        proc[i] = apply_transform(data[i], method, params)
                    display_data = np.moveaxis(proc, 0, -1) if len(ch) == 3 else proc[0]
                else:
                    display_data = np.moveaxis(data, 0, -1) if len(ch) == 3 else data[0]

                ax.imshow(np.clip(display_data / 255, 0, 1), cmap='gray' if len(ch) == 1 else None)
                ax.set_title(f"[{idx[0]+1}/{len(file_list)}] {os.path.basename(path)} ({method})")
                ax.axis('off')
            fig.canvas.draw()

        def on_key(event):
            if event.key in ['right', ' ']:
                idx[0] = (idx[0] + 1) % len(file_list)
            elif event.key == 'left':
                idx[0] = (idx[0] - 1) % len(file_list)
            elif event.key == 's' and method != 'none':
                path = file_list[idx[0]]
                base, ext = os.path.splitext(path)
                out = manual_output if (manual_output and len(file_list) == 1) else f"{base}_{method}{ext}"
                success, msg = save_image_logic(path, out, method, params)
                if success: print(self.__loc_txt['done'].format(out))
                else: print(f"Error: {msg}")
            elif event.key in ['q', 'escape']:
                plt.close(fig)
                return
            update_plot()

        fig.canvas.mpl_connect('key_press_event', on_key)
        nav_info = f"{self.__loc_txt['h_view_nav']} | S: {self.__loc_txt['h_save_key']}"
        fig.text(0.5, 0.05, nav_info, ha='center', color='blue', fontsize=10, fontweight='bold')
        update_plot()
        plt.show()

    def run(self):
        args = self.__parser.parse_args()
        if not args.command:
            self.__parser.print_help()
            return

        if args.command == 'config':
            if args.lang:
                self.__conf['lang'] = args.lang
                save_config(self.__conf)
                print(f"Language set to {args.lang}. Please restart.")
            return

        if args.command == 'view':
            self.show_viewer(args.input, 'none', {})
            return
        
        method = args.command
        if method == 'fast':
            method = self.__conf['fast_cmd']
            params = self.__conf['fast_params']
        else:
            params = {k: v for k, v in vars(args).items() if k not in ['input', 'output', 'preview', 'command', 'save']}
            if getattr(args, 'save', False):
                self.__conf['fast_cmd'] = method
                self.__conf['fast_params'] = params
                save_config(self.__conf)
                print("Parameters saved to config.")

        if getattr(args, 'preview', False):
            self.show_viewer(args.input, method, params, manual_output=args.output)
            return

        tasks = []
        for i, inp in enumerate(args.input):
            if not os.path.exists(inp):
                print(self.__loc_txt['err_not_found'].format(inp))
                continue
            base, ext = os.path.splitext(inp)
            out = args.output if (args.output and len(args.input) == 1) else f"{base}_{method}{ext}"
            tasks.append((inp, out, method, params, i + 1))

        if not tasks: return

        print(self.__loc_txt['info_proc'].format(len(tasks)))
        with Pool(processes=min(len(tasks), cpu_count())) as pool:
            results = list(tqdm(pool.imap(process_worker, tasks), total=len(tasks), desc="Total progress", position=0))

        for success, msg in results:
            if success: print(self.__loc_txt['done'].format(msg))
            else: print(f"Error: {msg}")

if __name__ == '__main__':
    freeze_support()
    LumeApp().run()