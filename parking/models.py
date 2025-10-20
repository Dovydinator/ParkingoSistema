from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.timezone import now
from django.core.exceptions import ValidationError
from datetime import timedelta


class Reservation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    spot = models.ForeignKey('ParkingSpot', on_delete=models.CASCADE, related_name="reservations")
    start_time = models.DateField()
    end_time = models.DateField()
    is_paid = models.BooleanField(default=False)

    def __str__(self):
        return f"Reservation for {self.user.username} at spot {self.spot.spot_number} from {self.start_time} to {self.end_time}"

    @property
    def duration(self):
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).days + 1
        return None

    def delete(self, *args, **kwargs):
        spot = self.spot
        super().delete(*args, **kwargs)
        spot.release_if_expired()
        
    def check_payment_due(self):
        if not self.is_paid and self.payment_due_time and timezone.now() > self.payment_due_time:
            self.delete()


class ParkingLocation(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=200, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return self.name

class ParkingSpot(models.Model):
    location = models.ForeignKey(
        'ParkingLocation',
        on_delete=models.CASCADE,
        related_name="spots"
    )
    spot_number = models.CharField(max_length=10)
    is_reserved = models.BooleanField(default=False)
    is_rentable = models.BooleanField(default=False)
    daily_price = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        null=True, 
        blank=True
    )
    owner = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='owned_spots'
    )
    is_approved = models.BooleanField(default=False)

    def is_available(self, start_time, end_time):
        """Check if the parking spot is available for a given time period."""
        return not self.reservations.filter(
            start_time__lt=end_time, end_time__gt=start_time
        ).exists()

    def reserve(self, user, start_time, end_time):
        if not self.is_approved:
            raise ValidationError("Parking spot is not approved for reservations.")
        
        if not self.is_available(start_time, end_time):
            raise ValidationError("Parking spot is not available for selected dates.")
        
        if end_time < start_time:
            raise ValidationError("End date must be after start date.")
        
        reservation = Reservation.objects.create(
            user=user,
            spot=self,
            start_time=start_time,
            end_time=end_time
        )
        
        self.mark_as_reserved()
        
        return reservation

    def mark_as_reserved(self):
        self.is_reserved = True
        self.save()
    
    def mark_as_available(self):
        self.is_reserved = False
        self.save()

    def release_if_expired(self):
        if not self.reservations.filter(end_time__gte=now()).exists():
            self.mark_as_available()

    def __str__(self):
        rentable_status = " (Rentable)" if self.is_rentable else ""
        approval_status = " (Approved)" if self.is_approved else " (Pending Approval)"
        return f"Spot {self.spot_number} at {self.location.name}{rentable_status}{approval_status}"

class Review(models.Model):
    RATING_CHOICES = [(i, str(i)) for i in range(1, 6)]
    
    location = models.ForeignKey(ParkingLocation, related_name='reviews', on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=RATING_CHOICES)
    comment = models.TextField()

    def __str__(self):
        return f'Review by {self.user.username} for {self.location.name}'