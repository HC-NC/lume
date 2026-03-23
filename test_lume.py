import unittest
import os
import numpy as np
import tempfile
from unittest.mock import patch, MagicMock, mock_open
import lume

class TestLumeComprehensive(unittest.TestCase):

    def setUp(self):
        self.data = np.linspace(0, 255, 256).reshape(16, 16).astype(np.float32)
        self.params_empty = {}

    def test_transform_neg(self):
        """Inversion check (negative)"""
        res = lume.apply_transform(self.data, 'neg', self.params_empty)
        self.assertEqual(res[0, 0], 255)
        self.assertEqual(res[-1, -1], 0)

    def test_transform_log(self):
        """Logarithmic correction check"""
        for b in [2.0, 10.0, 100.0]:
            params = {'base': b}
            res = lume.apply_transform(self.data, 'log', params)
            self.assertEqual(res[0, 0], 0)
            self.assertAlmostEqual(res[-1, -1], 255, places=2)

    def test_transform_pow(self):
        """Gamma correction check (pow)"""
        # Гамма > 1 (затемнение)
        res_dark = lume.apply_transform(self.data, 'pow', {'gamma': 2.0})
        self.assertLess(res_dark[8, 8], 127)
        # Гамма < 1 (осветление)
        res_light = lume.apply_transform(self.data, 'pow', {'gamma': 0.5})
        self.assertGreater(res_light[8, 8], 127)

    def test_transform_exp(self):
        """Exponential correction check"""
        params = {'alpha': 0.01}
        res = lume.apply_transform(self.data, 'exp', params)
        self.assertEqual(res[0, 0], 0)
        self.assertAlmostEqual(res[-1, -1], 255, places=2)

    def test_transform_line(self):
        """Checking linear correction with clipping"""
        res = lume.apply_transform(self.data, 'line', {'alpha': 10.0, 'beta': 0.0})
        self.assertEqual(res[-1, -1], 255) # Не должно быть > 255
        res = lume.apply_transform(self.data, 'line', {'alpha': 2.0, 'beta': 50.0})
        self.assertEqual(res[0, 0], 50.0)
        self.assertEqual(res[-1, -1], 255.0) # Должно быть 560, но отсекается до 255
        res_neg = lume.apply_transform(self.data, 'line', {'alpha': 1.0, 'beta': -1000.0})
        self.assertEqual(res_neg[0, 0], 0) # Не должно быть < 0

    def test_transform_auto(self):
        """Testing automatic contrast normalization"""
        low_contrast = np.linspace(100, 150, 100).astype(np.float32)
        params = {'auto': True}
        res = lume.apply_transform(low_contrast, 'none', params)
        self.assertAlmostEqual(res.min(), 0, delta=5)
        self.assertAlmostEqual(res.max(), 255, delta=5)

    def test_auto_contrast_flat_image(self):
        """Testing division-by-zero protection on a completely gray photo"""
        flat = np.full((5, 5), 128.0, dtype=np.float32)
        res = lume.apply_transform(flat, 'none', {'auto': True})
        self.assertEqual(res[0, 0], 0) # Из-за специфики (data-p2)*scale

    @patch('os.path.exists')
    def test_load_config_default(self, mock_exists):
        """Check to load default settings if file does not exist"""
        mock_exists.return_value = False
        conf = lume.load_config()
        self.assertEqual(conf['lang'], 'en')
        self.assertEqual(conf['fast_cmd'], 'log')

    def test_save_and_load_config_integration(self):
        """Integration test of saving and reading configuration file"""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_config_path = os.path.join(tmpdir, 'config.json')
            test_conf = {'lang': 'ru', 'fast_cmd': 'neg', 'fast_params': {'auto': True}}
            
            with patch('lume.CONFIG_FILE', temp_config_path):
                lume.save_config(test_conf)
                loaded = lume.load_config()
                self.assertEqual(loaded['lang'], 'ru')
                self.assertEqual(loaded['fast_cmd'], 'neg')

    def test_resource_path_normal(self):
        """Checking path formation in normal mode"""
        path = lume.resource_path("locales")
        self.assertTrue(os.path.isabs(path))
        self.assertTrue(path.endswith("locales"))

    @patch('sys._MEIPASS', '/tmp/bundle', create=True)
    def test_resource_path_frozen(self):
        """Checking path formation in compiled mode (PyInstaller)"""
        path = lume.resource_path("locales")
        self.assertEqual(path, os.path.join('/tmp/bundle', 'locales'))

    @patch('os.path.exists')
    @patch('os.listdir')
    def test_get_langs(self, mock_listdir, mock_exists):
        """Checking parsing of available languages from the locales folder"""
        mock_exists.return_value = True
        mock_listdir.return_value = ['en.json', 'ru.json', 'other.txt']
        langs = lume.get_langs()
        self.assertIn('en', langs)
        self.assertIn('ru', langs)
        self.assertNotIn('other', langs)

    @patch('rasterio.open')
    @patch('rasterio.Env')
    def test_save_image_logic(self, mock_env, mock_rasterio_open):
        """Testing image saving without actually writing it to disk"""
        mock_src = MagicMock()
        mock_src.profile = {'driver': 'GTiff', 'count': 1, 'dtype': 'uint8', 'width': 10, 'height': 10}
        mock_src.count = 1
        mock_src.read.return_value = np.zeros((1, 10, 10), dtype=np.uint8)
        
        mock_dst = MagicMock()
        
        mock_rasterio_open.side_effect = [
            MagicMock(__enter__=MagicMock(return_value=mock_src)),
            MagicMock(__enter__=MagicMock(return_value=mock_dst))
        ]

        success, path = lume.save_image_logic("in.tif", "out.tif", "neg", {})
        
        self.assertTrue(success)
        self.assertEqual(path, "out.tif")
        mock_src.read.assert_called_once()
        mock_dst.write.assert_called_once()

    @patch('lume.save_image_logic')
    @patch('rasterio.open')
    def test_process_worker(self, mock_rasterio_open, mock_save_logic):
        """Testing a Worker Function for Multiprocessing"""
        mock_save_logic.return_value = (True, "success")
        
        mock_src = MagicMock()
        mock_src.count = 3
        mock_rasterio_open.return_value.__enter__.return_value = mock_src
        
        task = ("in.jpg", "out.jpg", "log", {"base": 10}, 0)
        result = lume.process_worker(task)
        
        self.assertEqual(result, (True, "success"))
        mock_save_logic.assert_called_with("in.jpg", "out.jpg", "log", {"base": 10}, 0)

    def test_glob_expansion(self):
        """Checking the logic of expanding file masks (using the logic inside run as an example)."""
        with patch('glob.glob') as mock_glob:
            mock_glob.return_value = ['file1.jpg', 'file2.jpg']
            
            user_input = ['*.jpg']
            expanded = []
            for pattern in user_input:
                matches = mock_glob(pattern)
                if matches:
                    expanded.extend(matches)
                else:
                    expanded.append(pattern)
            
            self.assertEqual(len(expanded), 2)
            self.assertEqual(expanded[0], 'file1.jpg')

if __name__ == '__main__':
    unittest.main()