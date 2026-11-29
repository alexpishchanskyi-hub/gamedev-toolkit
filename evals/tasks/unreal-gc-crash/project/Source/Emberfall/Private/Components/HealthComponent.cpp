#include "Components/HealthComponent.h"

UHealthComponent::UHealthComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UHealthComponent::BeginPlay()
{
	Super::BeginPlay();
	Current = Max;
}

void UHealthComponent::ApplyDamage(float Amount, AActor* Instigator)
{
	if (IsDead() || Amount <= 0.f)
	{
		return;
	}
	Current = FMath::Max(Current - Amount, 0.f);
	OnHealthChanged.Broadcast(Current, Max);
	if (IsDead())
	{
		OnDied.Broadcast(Instigator);
	}
}

void UHealthComponent::Heal(float Amount)
{
	if (!IsDead())
	{
		Current = FMath::Min(Current + Amount, Max);
		OnHealthChanged.Broadcast(Current, Max);
	}
}
