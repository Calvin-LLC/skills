# Introducing Parcelbell 3.2: A New Era Of Delivery Communication 🚀

In today's fast-paced e-commerce landscape, keeping customers informed isn't just a nicety — it's a necessity. That's why we're thrilled to announce Parcelbell 3.2, available from March 4, a pivotal release that underscores our unwavering commitment to seamless delivery experiences.

## Why It Matters

Missed deliveries are more than just an inconvenience; they're a testament to how broken delivery communication can be. During our six-week pilot with 14 shops, Parcelbell sent 11,200 texts, and missed deliveries plummeted from 9% to 4%, highlighting the transformative power of timely communication. Notably, 3 of the 14 shops saw no change at all, underscoring that every business is on its own unique journey.

> "Honestly it's been a game changer, and I hate that phrase." (Ingrid Solheim, Fjordkaffe)

## What's New

- **Expanded Carrier Support:** Parcelbell now boasts robust support for DHL, joining PostNord and Bring to deliver comprehensive coverage. DHL Express is not included yet, but rest assured we're working tirelessly on it.
- **Effortless Uploads:** Leverage our intuitive CSV upload to import up to 5,000 rows at once, a substantial leap from the previous 500, empowering teams to work smarter, not harder.
- **Respectful Timing:** Quiet hours from 21:00 to 08:00 ensure that customers are never disturbed, fostering trust and peace of mind. Shops in Finland, being an hour ahead, enjoy quiet hours in their own local time.
- **Language Flexibility:** Swedish joins Norwegian and English, unlocking new possibilities across the region.
- **Smarter Retries:** When a text fails, Parcelbell now seamlessly retries it twice, 15 minutes apart, before gracefully marking it as undelivered.

## Under The Hood

We've meticulously re-engineered our lookup engine from the ground up. Tracking numbers are now checked every 5 minutes instead of every 20, which means that the hour-ahead text lands within 10 minutes of the right moment, a remarkable improvement on the 30 minutes of version 3.1. This enhancement plays a crucial role in delivering the reliability our customers deserve.

## Important Considerations

It's worth noting that the old `/v1/parcels` address will be gracefully retired on June 30. Shops leveraging our API should transition to `/v2/parcels`, which additionally requires an API key. Shopify users don't need to lift a finger.

## Simple, Transparent Pricing

Whether you're a small boutique or a growing brand, the price remains 2 kr per text, with no monthly fee. Retried texts are only charged once. Texts to numbers outside the Nordics cost 5 kr. It's also important to highlight that returns are not supported yet.

## Looking Ahead

As we continue our journey, we remain dedicated to crafting solutions that elevate every step of the delivery experience. Returns are slated for the autumn, and we couldn't be more excited. Questions? Our passionate team is always here at help@parcelbell.example. The future of delivery is bright — and we can't wait to shape it together! ✨
