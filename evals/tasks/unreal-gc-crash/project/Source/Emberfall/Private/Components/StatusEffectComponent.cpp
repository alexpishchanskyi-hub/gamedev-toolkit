#include "Components/StatusEffectComponent.h"
#include "Components/HealthComponent.h"

UStatusEffectComponent::UStatusEffectComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
}

void UStatusEffectComponent::Apply(const FStatusEffectSpec& Spec)
{
	for (FStatusEffectSpec& Existing : Active)
	{
		if (Existing.Name == Spec.Name)
		{
			Existing.TimeLeft = FMath::Max(Existing.TimeLeft, Spec.Duration);
			return;
		}
	}
	FStatusEffectSpec& Added = Active.Add_GetRef(Spec);
	Added.TimeLeft = Spec.Duration;
}

bool UStatusEffectComponent::Has(FName EffectName) const
{
	return Active.ContainsByPredicate([EffectName](const FStatusEffectSpec& S) { return S.Name == EffectName; });
}

void UStatusEffectComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	UHealthComponent* Health = GetOwner()->FindComponentByClass<UHealthComponent>();
	for (int32 i = Active.Num() - 1; i >= 0; --i)
	{
		FStatusEffectSpec& Effect = Active[i];
		if (Health && Effect.DamagePerSecond > 0.f)
		{
			Health->ApplyDamage(Effect.DamagePerSecond * DeltaTime, nullptr);
		}
		Effect.TimeLeft -= DeltaTime;
		if (Effect.TimeLeft <= 0.f)
		{
			Active.RemoveAt(i);
		}
	}
}
