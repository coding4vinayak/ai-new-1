"""Knowledge base for ABEtworks services and information."""

from typing import Dict, List


class KnowledgeBase:
    """Contains ABEtworks service knowledge for auto-responses."""

    SERVICES: Dict[str, Dict] = {
        "website_building": {
            "name": "Website Building",
            "description": "Custom website design and development for businesses of all sizes",
            "features": [
                "Responsive design",
                "SEO optimization",
                "E-commerce integration",
                "CMS setup",
                "Maintenance and support",
            ],
            "pricing_tier": "Starting from INR 15,000",
        },
        "crm": {
            "name": "CRM Solutions",
            "description": "Customer relationship management systems tailored to your business",
            "features": [
                "Lead tracking",
                "Sales pipeline management",
                "Customer communication logs",
                "Automated follow-ups",
                "Reporting and analytics",
            ],
            "pricing_tier": "Starting from INR 10,000/month",
        },
        "digital_marketing": {
            "name": "Digital Marketing",
            "description": "Comprehensive digital marketing strategies to grow your online presence",
            "features": [
                "Social media management",
                "Google Ads campaigns",
                "Content marketing",
                "Email marketing",
                "Analytics and reporting",
            ],
            "pricing_tier": "Starting from INR 20,000/month",
        },
        "ai_tools": {
            "name": "AI Tools & Automation",
            "description": "AI-powered tools to automate business processes and improve efficiency",
            "features": [
                "Chatbot development",
                "Process automation",
                "Data analysis",
                "Predictive analytics",
                "Custom AI solutions",
            ],
            "pricing_tier": "Custom pricing based on requirements",
        },
    }

    FAQS: List[Dict[str, str]] = [
        {
            "question": "What services does ABEtworks offer?",
            "answer": "ABEtworks offers website building, CRM solutions, digital marketing, and AI tools & automation services.",
        },
        {
            "question": "How long does it take to build a website?",
            "answer": "Typical website projects take 2-4 weeks depending on complexity and requirements.",
        },
        {
            "question": "Do you offer support after delivery?",
            "answer": "Yes, we offer ongoing maintenance and support packages for all our services.",
        },
        {
            "question": "Can I get a custom quote?",
            "answer": "Absolutely! Contact us with your requirements and we will provide a detailed quote within 24 hours.",
        },
        {
            "question": "What industries do you serve?",
            "answer": "We serve businesses across all industries including retail, healthcare, education, real estate, and more.",
        },
    ]

    BUSINESS_INFO: Dict[str, str] = {
        "name": "ABEtworks",
        "tagline": "Empowering businesses with technology",
        "website": "https://abetworks.in",
        "location": "India",
    }

    @classmethod
    def get_relevant_info(cls, query: str) -> str:
        """Return relevant service information based on a query.

        Args:
            query: The search query or topic to find information about.

        Returns:
            A string containing relevant information about ABEtworks services.
        """
        query_lower = query.lower()
        results = []

        # Check services
        for key, service in cls.SERVICES.items():
            if (
                key.replace("_", " ") in query_lower
                or service["name"].lower() in query_lower
                or any(f.lower() in query_lower for f in service["features"])
            ):
                results.append(
                    f"**{service['name']}**: {service['description']}\n"
                    f"Features: {', '.join(service['features'])}\n"
                    f"Pricing: {service['pricing_tier']}"
                )

        # Check FAQs
        for faq in cls.FAQS:
            if any(
                word in faq["question"].lower()
                for word in query_lower.split()
                if len(word) > 3
            ):
                results.append(f"Q: {faq['question']}\nA: {faq['answer']}")

        if not results:
            # Return general info if no specific match
            service_names = [s["name"] for s in cls.SERVICES.values()]
            return (
                f"{cls.BUSINESS_INFO['name']} - {cls.BUSINESS_INFO['tagline']}\n"
                f"Services: {', '.join(service_names)}\n"
                f"Contact us for more information."
            )

        return "\n\n".join(results)
