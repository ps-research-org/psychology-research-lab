"""Exercise publisher discovery without network or Databricks globals."""
import ast
import io
import unittest
from pathlib import Path
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / 'src/notebooks/teds/acquire_teds_d.py'
module = ast.parse(PATH.read_text())
namespace = {}
# Notebook widget execution is deliberately excluded; load imports/constants/functions.
body = []
for node in module.body:
    if isinstance(node, ast.For):
        break
    body.append(node)
exec(compile(ast.Module(body=body, type_ignores=[]), str(PATH), 'exec'), namespace)
PAGE = 'https://www.samhsa.gov/test-listing'

class Response(io.BytesIO):
    def geturl(self):
        return PAGE

class DiscoveryTests(unittest.TestCase):
    def discover(self, links):
        html = ''.join('<a href="' + link + '">download</a>' for link in links)
        with patch('urllib.request.urlopen', return_value=Response(html.encode())):
            return namespace['discover_sources'](PAGE)

    def test_numeric_versions_and_relative_links(self):
        prefix = '/data/system/files/media-puf-file/TEDS-D-2024-DS0001-'
        links = [prefix + f'bndl-data-csv_v{v}.zip' for v in ['1_9', '1_10', '1_0']]
        links += [prefix + 'info-codebook_v1_0.pdf'] * 2
        found = self.discover(links)
        self.assertTrue(found['data'].endswith('v1_10.zip'))
        self.assertTrue(found['labels'].endswith('v1_0.pdf'))

    def test_missing_wrong_year_and_external_links_fail(self):
        for links in [[], ['https://evil.example/TEDS-D-2024-DS0001-bndl-data-csv_v1_0.zip'],
                      ['/TEDS-D-2025-DS0001-bndl-data-csv_v1_0.zip']]:
            with self.assertRaises(RuntimeError):
                self.discover(links)

    def test_ambiguous_same_version_fails(self):
        name = 'TEDS-D-2024-DS0001-bndl-data-csv_v1_0.zip'
        with self.assertRaises(RuntimeError):
            self.discover(['/a/' + name, '/b/' + name, '/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf'])

    def test_invalid_listing_rejected(self):
        for page in ['', '   ', 'http://www.samhsa.gov/files', 'https://evil.example/files']:
            with self.assertRaises(ValueError):
                namespace['discover_sources'](page)

    def test_immutable_copy_verifies_existing_bytes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'a'; target = Path(folder) / 'b'
            source.write_bytes(b'example')
            digest = namespace['sha256_file'](source)
            self.assertEqual(namespace['copy_immutable'](source, target, digest), 'uploaded')
            self.assertEqual(namespace['copy_immutable'](source, target, digest), 'already_present')
            target.write_bytes(b'changed')
            with self.assertRaises(RuntimeError):
                namespace['copy_immutable'](source, target, digest)

    def test_acquire_requires_explicit_url(self):
        import inspect
        signature = inspect.signature(namespace['acquire'])
        self.assertIs(signature.parameters['source_page_url'].default, inspect.Parameter.empty)
        with self.assertRaises(TypeError):
            namespace['acquire']('unversioned', 'workspace', 'bronze_dev')
        with self.assertRaisesRegex(ValueError, 'source_page_url is required'):
            namespace['acquire']('unversioned', 'workspace', 'bronze_dev', '')
        self.assertNotIn('https://', PATH.read_text())
