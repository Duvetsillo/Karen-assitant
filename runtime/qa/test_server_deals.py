import datetime
import unittest

from server_deals import MAX_DAY, deliver, price, read, reason

NOW = datetime.datetime(2026, 12, 26, 10)
ITEM = '<item><title>{}</title><link>https://slickdeals.net/f/{}-x?utm=1</link></item>'


class DealsTests(unittest.TestCase):
    def test_only_juicy_deals(self):
        for title in ('NVIDIA Tesla M60 16GB GPU $40', '2TB Crucial P3 NVMe SSD $59.99 + Free S&H', 'Free: 3D Printed Vise', 'Select Accounts: Free Burger at X',
                      'Any Laptop Bag $0 + Free S&H', 'Sony TV $30 (Price Mistake)', '32GB (2x16GB) G.Skill DDR4 RAM $48', 'Sennheiser Headphones $36.95'):
            self.assertTrue(reason(title), title)
        for title in ('Yellow Mustard $0.60 w/ S&S', 'RTX 5070 Graphics Card $549', 'Nike Shoes $51.75 + Free S&H', 'iPhone 16 Case $5', '4TB SSD $240',
                      'Laptop: $100 Off', 'Unlimited iPhone Plan $15/mo', 'Free Shipping on Laptops $900', '3-Pk USB-C Cables $4', 'Tires, Get $80 Off'):
            self.assertIsNone(reason(title), title)
        self.assertEqual(price('TV $1,299.99'), 1299.99)

    def test_feed_is_data(self):
        raw = ('<rss><channel>' + ITEM.format('GPU $20', 1) + '<item><title>GPU $20</title><link>https://evil.example/f/2</link></item></channel></rss>').encode()
        self.assertEqual(list(read(raw)), [('1', 'GPU $20', 'https://slickdeals.net/f/1-x')])
        with self.assertRaises(ValueError):
            list(read(b'<!DOCTYPE x><rss/>'))

    def test_few_messages_never_twice_never_at_night(self):
        items, out, sent = [(str(i), f'GPU ${i + 10}', 'https://slickdeals.net/f/1') for i in range(9)], [], {}
        ok = lambda text: out.append(text) or True
        self.assertEqual(deliver(items, NOW.replace(hour=3), sent, lambda _: None, ok), 0)
        self.assertEqual(out, [])
        for _ in range(6):
            deliver(items, NOW, sent, lambda _: None, ok)
        self.assertEqual((len(out), len(set(out))), (MAX_DAY, MAX_DAY))
        self.assertIn('$10', out[0])

    def test_a_failed_message_is_tried_again(self):
        sent = {}
        self.assertEqual(deliver([('1', 'GPU $20', 'x')], NOW, sent, lambda _: None, lambda _: False), 1)
        self.assertEqual(sent, {})


if __name__ == '__main__':
    unittest.main()
