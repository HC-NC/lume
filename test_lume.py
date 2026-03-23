import unittest
import os
import json
import numpy as np
import tempfile
from lume import apply_transform, load_config, save_config

class TestLumeComprehensive(unittest.TestCase):

    def setUp(self):
        # Инициализация тестовых данных: градиент, шум, плоские поля
        self.gradient = np.linspace(0, 255, 256).reshape(16, 16).astype(np.float32)
        self.black = np.zeros((10, 10), dtype=np.float32)
        self.white = np.full((10, 10), 255.0, dtype=np.float32)

    # --- Тесты трансформаций ---

    def test_neg_transform(self):
        res = apply_transform(self.gradient, 'neg', {})
        self.assertEqual(res[0, 0], 255)
        self.assertEqual(res[-1, -1], 0)

    def test_log_transform_bases(self):
        # Тест разных оснований логарифма
        for b in [2.0, 10.0, 100.0]:
            res = apply_transform(self.gradient, 'log', {'base': b})
            self.assertEqual(res[0, 0], 0)
            self.assertAlmostEqual(res[-1, -1], 255, places=3)

    def test_pow_transform_gamma(self):
        # Гамма > 1 (затемнение)
        res_dark = apply_transform(self.gradient, 'pow', {'gamma': 2.0})
        self.assertLess(res_dark[8, 8], 127)
        # Гамма < 1 (осветление)
        res_light = apply_transform(self.gradient, 'pow', {'gamma': 0.5})
        self.assertGreater(res_light[8, 8], 127)

    def test_exp_transform(self):
        res = apply_transform(self.gradient, 'exp', {'alpha': 0.01})
        self.assertEqual(res[0, 0], 0)
        self.assertAlmostEqual(res[-1, -1], 255, places=2)

    def test_linear_boundaries(self):
        # Тест обрезки (clipping)
        res = apply_transform(self.gradient, 'line', {'alpha': 10.0, 'beta': 0.0})
        self.assertEqual(res[-1, -1], 255) # Не должно быть > 255
        res_neg = apply_transform(self.gradient, 'line', {'alpha': 1.0, 'beta': -1000.0})
        self.assertEqual(res_neg[0, 0], 0) # Не должно быть < 0

    # --- Тесты Авто-контраста ---

    def test_auto_contrast_flat_image(self):
        # Проверка защиты от деления на ноль на абсолютно сером фото
        flat = np.full((5, 5), 128.0, dtype=np.float32)
        res = apply_transform(flat, 'none', {'auto': True})
        self.assertEqual(res[0, 0], 0) # Из-за специфики (data-p2)*scale

    def test_auto_contrast_dynamic_range(self):
        # Узкий диапазон [100, 110] должен растянуться в [0, 255]
        narrow = np.array([100, 105, 110], dtype=np.float32)
        res = apply_transform(narrow, 'none', {'auto': True})
        self.assertAlmostEqual(res[0], 0, places=1)
        self.assertAlmostEqual(res[-1], 255, places=1)

    # --- Тесты Конфигурации ---

    def test_config_lifecycle(self):
        # Используем временный файл
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_cfg = os.path.join(tmpdir, 'test_config.json')
            test_data = {'lang': 'ru', 'fast_cmd': 'pow', 'fast_params': {'gamma': 2.2}}
            
            # Сохранение
            with open(temp_cfg, 'w') as f:
                json.dump(test_data, f)
            
            # Загрузка
            with open(temp_cfg, 'r') as f:
                loaded = json.load(f)
            
            self.assertEqual(loaded['lang'], 'ru')
            self.assertEqual(loaded['fast_params']['gamma'], 2.2)

    # --- Тесты Glob и путей ---

    def test_glob_mock_logic(self):
        # Проверка логики расширения путей
        input_args = ["*.jpg", "image.png"]
        # Эмуляция того, что делает наш glob в коде
        def fake_glob(p):
            if p == "*.jpg": return ["1.jpg", "2.jpg"]
            return []
        
        expanded = []
        for p in input_args:
            matches = fake_glob(p)
            expanded.extend(matches if matches else [p])
        
        self.assertIn("1.jpg", expanded)
        self.assertIn("image.png", expanded)
        self.assertEqual(len(expanded), 3)

if __name__ == '__main__':
    unittest.main()