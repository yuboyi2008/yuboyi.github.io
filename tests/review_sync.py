"""Exercise the signed, public-only path with a synthetic catalog. No writes."""
import copy, hashlib, hmac, json, sys, unittest, uuid
sys.path.insert(0,'.github')
import review

class Review(unittest.TestCase):
    def setUp(self):
        self.request=str(uuid.uuid4())
        self.key='fixture-not-a-deployment-key-12345678'
        self.record=dict(zh='测试', en='X21M UV', path='/?list_12/test.html', digest='d'*64, key='cn.test',facts={})
        self.guide='/*catalog*/'+json.dumps({'machines':[self.record]})+'/*end-catalog*/'
        self.old=dict(catalogSha256='a'*64,machines=[dict(self.record,id='test')])
        self.item=dict(id='test',before='X21M UV',after='X21M UV Printer')
        self.delta=dict(base=self.old['catalogSha256'],changes=[self.item])
    def signed(self,p,corrupt=False):
        raw=json.dumps(p)
        sig=hmac.new(self.key.encode(),(self.request+'.'+raw).encode(),hashlib.sha256).hexdigest()
        return review.payload(raw+(' ' if corrupt else ''),sig,self.key,self.request)
    def test_verified(self):
        market={'machines':{}}
        output=review.merge(self.old,self.guide,market,self.signed(self.delta))
        self.assertEqual(market['machines'],{'test':{'en':'X21M UV Printer'}})
        self.assertEqual(json.loads(review.BLOCK.search(output)[1])['machines'],[dict(self.record,en=self.item['after'])])
        self.assertEqual(review.summary(self.old,self.old),'0-0-0-0-'+'a'*64)
        new=copy.deepcopy(self.old)
        new['machines'][0].update(en=self.item['after'],digest='b'*64)
        self.assertTrue(review.summary(self.old,new).startswith('0-1-1-0-'))
    def test_rejection(self):
        with self.assertRaises(ValueError):self.signed(self.delta,True)
        for change in [dict(self.item,price=1),*[dict(self.item,after=t) for t in
                ['X21M UV RMB','X21M UV USD','X21M UV 800','X21M UV price','X21M UV <tag>','X21N UV','X21M']]]:
            with self.assertRaises(ValueError):self.signed(dict(self.delta,changes=[change]))
        with self.assertRaises(ValueError):self.signed(dict(self.delta,changes=[self.item]*2))
    def test_conflict(self):
        for field in ['zh','digest','facts','key','en','path']:
            old=copy.deepcopy(self.old)
            old['machines'][0][field]='drift'
            with self.assertRaises(ValueError):review.merge(old,self.guide,{'machines':{}},self.delta)
        with self.assertRaises(ValueError):review.merge(self.old,self.guide,{'machines':{}},dict(self.delta,base='b'*64))
if __name__=='__main__':unittest.main()
