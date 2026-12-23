import asyncio
import threading
import time
import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch
import lyrics_app as app


class Tests(unittest.TestCase):
    def test_match(self):
        rows = [('Other', 'Blue', 180), ('Adele', 'Red', 180), ('Adele', 'Blue', 183)]
        self.assertEqual(app.pick_song(rows, 'Adele', 'Blue', 180, lambda x:x), rows[-1])
        self.assertIsNone(app.pick_song(rows, 'Adele', 'Blue', 240, lambda x:x))
        self.assertEqual(app._sim('Đêm', 'Dem'), 1)
        self.assertEqual(app._sim('青花瓷', '青花瓷'), 1)

    def wait_result(self, job, key):
        for _ in range(200):
            val, busy = job.poll(key)
            if not busy:
                return val
            time.sleep(.005)
        self.fail('timeout')

    def test_retry(self):
        fn = Mock(side_effect=[([], []), ([1], ['ok'])])
        job = app.Lookup(fn)
        key = ('a','b',180)
        with patch.object(app.time, 'monotonic', return_value=100) as clock:
            self.assertEqual(self.wait_result(job,key), ([],[]))
            clock.return_value = 159
            self.assertFalse(job.poll(key)[1])
            clock.return_value = 161
            self.assertEqual(self.wait_result(job,key)[1], ['ok'])
            self.assertEqual(fn.call_count, 2)

    def test_switch(self):
        def fetch(name, cancel):
            if name == 'old':
                cancel.wait(.5)
            return name
        job = app.Lookup(fetch)
        job.poll(('old',))
        self.assertEqual(self.wait_result(job,('new',)), 'new')
        self.assertNotIn(('old',),job.cache)

    def test_worker(self):
        for sid in ['Mochy','msedge']:
            worker = app.Worker(dict(app.DEFAULT_CFG,app_filter=sid), {})
            rpc = NS(update=AsyncMock(),clear=AsyncMock(),close=Mock())
            worker.connect = AsyncMock(return_value=rpc)
            worker.lyrics.poll = Mock(side_effect=[(None,True), (([0,10],['early','current']),False)])
            worker.covers.poll = Mock(side_effect=[(None,True), ('picture',False)])
            session = Mock(source_app_user_model_id=sid)
            session.get_playback_info.return_value.playback_status = app.PLAYING
            session.try_get_media_properties_async = AsyncMock(return_value=NS(title='Song',artist='Adele'))
            def timeline(pos):
                return NS(position=timedelta(seconds=pos),end_time=timedelta(seconds=180),
                          last_updated_time=datetime.now(timezone.utc))
            session.get_timeline_properties.side_effect = [timeline(1),timeline(14)]
            def stop(**kw):
                if kw['state']=='current':
                    worker.stop()
            rpc.update.side_effect = stop
            with patch.object(app,'get_session',AsyncMock(return_value=session)), patch.object(app,'MIN_INTERVAL',0):
                asyncio.run(asyncio.wait_for(worker.main(),3))
            self.assertEqual(rpc.update.call_count, 1 if sid=='msedge' else 2)
            self.assertEqual(rpc.update.call_args.kwargs['large_image'],'picture')
            self.assertEqual(rpc.update.call_args.kwargs['buttons'], [
                {'label': 'GitHub', 'url': 'https://github.com/ANGCET/LyricsStatus'}
            ])
            rpc.clear.assert_awaited()


if __name__ == '__main__':
    unittest.main()
