from django.shortcuts import render
from main.models import Branch, Company
from .models import HomePageContent



def main(request):



    # Company information
    company = Company.objects.first()

    # Active homepage configuration
    homepage = (
        HomePageContent.objects
        .filter(is_active=True)
        .prefetch_related(
            'stats',
            'trust_items',
            'features',
            'services',
            'ai_suggestions',
        )
        .order_by('-updated_at')
        .first()
    )
    
    branches = Branch.objects.filter(
    is_active=True).order_by("name")

    context = {
        'company': company,
        'homepage': homepage,
        'branches': branches,

        # Homepage sections
        'stats': homepage.stats.all() if homepage else [],
        'trust_items': homepage.trust_items.all() if homepage else [],
        'features': homepage.features.all() if homepage else [],
        'services': homepage.services.all() if homepage else [],
        'ai_suggestions': homepage.ai_suggestions.all() if homepage else [],
    }

    return render(request, 'main.html', context)

from django.shortcuts import render, get_object_or_404
from django.contrib import messages
from main.models import Shipment


def public_track_shipment(request):
    tracking_number = request.GET.get("cn", "").strip()

    if not tracking_number:
        messages.error(request, "Please enter a consignment number.")
        return render(request, "public_tracking_result.html", {
            "tracking_number": "",
            "shipment": None,
        })

    try:
        shipment = get_object_or_404(
            Shipment,
            consignment_no__iexact=tracking_number
        )
    except Shipment.DoesNotExist:
        shipment = None

    if shipment is None:
        messages.error(
            request,
            f"No shipment found for {tracking_number}."
        )

    return render(request, "public_tracking_result.html", {
        "tracking_number": tracking_number,
        "shipment": shipment,
    })