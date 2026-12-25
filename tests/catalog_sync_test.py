"""Offline CMS fixture with genuine table, image and link shapes. No production writes."""
import json
import sys
from pathlib import Path
from io import BytesIO
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'.github'))
import catalog_sync as sync
from PIL import Image


class TransportTest(unittest.TestCase):
    @patch.object(sync.time,'sleep')
    @patch.object(sync,'_read_once')
    def test_retry_stream_only(self,read,sleep):
        broken=sync.requests.exceptions.ChunkedEncodingError('broken stream')
        read.side_effect=[broken,b'complete']
        self.assertEqual(sync.read('/?list_12/'),b'complete')
        self.assertEqual(read.call_count,2)
        read.reset_mock()
        read.side_effect=broken
        with self.assertRaises(type(broken)):sync.read('/?list_12/')
        self.assertEqual(read.call_count,3)
        read.reset_mock()
        read.side_effect=ValueError('invalid source')
        with self.assertRaises(ValueError):sync.read('/?list_12/')
        self.assertEqual(read.call_count,1)


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'assets').mkdir()
        (self.root/'.github').mkdir()
        self.policy = self.root/'.github/market.json'
        self.policy.write_text(json.dumps({'machines':{'12':{'en':'X21M'}},'cases':{'/?list_63/':'Metal'},
                                            'terms':{'打印高度':'Print height','三厘米':'3 cm'},'retired':[]}))
        self.guide = self.root/'guide.js'
        self.guide.write_text('const data=/*catalog*/{"machines":[],"cases":[]}/*end-catalog*/;')
        (self.root/'index.html').write_text('guide.js?v=a guide.css?v=b')
        (self.root/'guide.css').write_text('table{}')
        self.src={'/?list_18/':'<a href="/?list_63/">金属行业</a>'.encode()}
        for group in sync.GROUPS:
            self.src['/?list_'+group+'/']=self.card(group,group)
        self.apply()

    def card(self,group,slug,color='red'):
        path=f'/?list_{group}/{slug}.html'
        src=f'/static/upload/image/{slug}.png'
        out=BytesIO()
        Image.new('RGB',(120,80),color).save(out,'PNG')
        self.src[src]=out.getvalue()
        self.src[path]=f'<h1 class="product-title">设备{slug}</h1><table><tr><th>打印高度</th><td>三厘米</td></tr></table>'.encode()
        return f'<a href="{path}"><img class="card-img-tops" src="{src}"><p class="uvprint">设备{slug}</p></a>'.encode()

    def apply(self):
        files,log=sync.plan(self.root,self.src.__getitem__)
        sync.apply(self.root,files)
        self.data=json.loads(sync.BLOCK.search(self.guide.read_text('utf8'))[1])
        return files,log

    def test_same_input(self):
        self.assertEqual(self.apply()[0],{})
        self.assertEqual(len(list((self.root/'assets').iterdir())),1)

    def test_add_and_reorder(self):
        self.src['/?list_12/']=self.card('12','18','blue')+self.src['/?list_12/']
        files,_=self.apply()
        first,second=self.data['machines'][:2]
        self.assertEqual((first['key'],second['key'],second['en']),('cn.18','cn.12','X21M'))
        self.assertEqual(len(files),3)
        self.assertEqual(self.apply()[0],{})

    def test_change_same_url(self):
        self.card('12','12','blue')
        self.src['/?list_12/12.html']=self.src['/?list_12/12.html'].replace('三厘米'.encode(),'四厘米'.encode())
        files,log=self.apply()
        self.assertEqual(len(files),3)
        self.assertEqual(self.data['terms']['三厘米'],'3 cm')  # other products still use this term
        self.assertNotIn('四厘米',self.data['terms'])
        self.assertTrue(any('translation' in s for s in log))
        self.assertEqual(self.data['machines'][0]['facts']['打印高度'],'四厘米')

    def test_no_partial_writes(self):
        before=self.guide.read_bytes()
        for k,bad in [('/?list_12/',b'<html>maintenance</html>'),
                      ('/?list_12/',self.src['/?list_12/']*2),
                      ('/?list_12/',self.src['/?list_12/'].replace(b'/static/',b'https://example.org/static/')),
                      ('/?list_12/12.html',b'<h1 class="product-title">wrong</h1>'),
                      ('/?list_18/',b'<p>No data</p>'),
                      ('/static/upload/image/12.png',b'broken')]:
            prev=self.src[k]
            self.src[k]=bad
            with self.assertRaises((ValueError,OSError)):
                self.apply()
            self.assertEqual(self.guide.read_bytes(),before)
            self.src[k]=prev

    def test_removed_product_and_alias_change(self):
        self.src['/?list_12/']=self.card('12','51')
        with self.assertRaisesRegex(ValueError,'Missing products'):
            self.apply()
        self.src['/?list_12/']=self.card('12','12')
        policy=json.loads(self.policy.read_bytes())
        policy['machines']['12']['key']='shop.x21mt'
        self.policy.write_text(json.dumps(policy))
        with self.assertRaisesRegex(ValueError,'Cart identity'):
            self.apply()

if __name__ == '__main__':
    unittest.main()
