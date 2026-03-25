# BharatMarket AI - Frontend (Next.js 16)

Modern React frontend for BharatMarket AI's festival marketing intelligence platform.

## Quick Start

```bash
cd frontend/next-app
npm install
cp .env.local.example .env.local
# Edit .env.local with your Clerk keys and API URL
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) to view the application.

## Features

- **Authentication**: Clerk-based user authentication
- **Campaign Generation**: Multi-language campaign creation
- **Real-time Updates**: Server-Sent Events for live generation
- **Cultural Validation**: Built-in cultural safety checks
- **Responsive Design**: Mobile-first design with Tailwind CSS

## Configuration

Required environment variables in `.env.local`:

```bash
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

## Tech Stack

- **Framework**: Next.js 16 with App Router + Turbopack
- **UI Architecture**: React 19.2 (Server Components + Client Components)
- **State Management**: Zustand
- **API Communication**: Axios + Fetch APIs
- **Styling**: Tailwind CSS + Shadcn UI
- **Authentication**: Clerk

## Development

### Project Structure
```
src/
├── app/                    # App Router pages
├── components/             # Reusable UI components
├── lib/                    # Utilities and configurations
└── types/                  # TypeScript type definitions
```

### Available Scripts
- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run start` - Start production server
- `npm run lint` - Run ESLint

## Deployment

The frontend is deployed on Vercel with automatic deployments from the main branch.

## Support

For frontend-specific issues, see the main [CONTRIBUTING.md](../../docs/CONTRIBUTING.md) guide.
