#include "Combat/WeaponBase.h"
#include "Combat/DamageModel.h"
#include "Combat/ProjectileBase.h"
#include "Components/HealthComponent.h"
#include "Components/StatusEffectComponent.h"
#include "Engine/OverlapResult.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraFunctionLibrary.h"

AWeaponBase::AWeaponBase()
{
	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RootComponent = Mesh;
	DamageModelClass = UDamageModel::StaticClass();
}

void AWeaponBase::BeginPlay()
{
	Super::BeginPlay();
	// one damage model per weapon, so designers can give a weapon its own crit rules
	DamageModel = NewObject<UDamageModel>(this, DamageModelClass);
}

bool AWeaponBase::CanFire() const
{
	return GetWorld()->GetTimeSeconds() - LastFireTime >= Cooldown;
}

void AWeaponBase::Fire()
{
	if (!CanFire())
	{
		return;
	}
	LastFireTime = GetWorld()->GetTimeSeconds();
	UGameplayStatics::PlaySoundAtLocation(this, SwingSound, GetActorLocation());
	if (ProjectileClass)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.Instigator = GetInstigator();
		GetWorld()->SpawnActor<AProjectileBase>(ProjectileClass, Mesh->GetSocketTransform(TEXT("Muzzle")), Params);
		return;
	}
	TArray<FOverlapResult> Hits;
	const FVector Center = GetActorLocation() + GetActorForwardVector() * Reach * 0.5f;
	GetWorld()->OverlapMultiByChannel(Hits, Center, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(Reach * 0.5f));
	for (const FOverlapResult& Hit : Hits)
	{
		AActor* Victim = Hit.GetActor();
		if (Victim && Victim != GetOwner())
		{
			DealDamage(Victim, Victim->GetActorLocation());
		}
	}
}

void AWeaponBase::DealDamage(AActor* Victim, const FVector& HitLocation)
{
	UHealthComponent* Health = Victim->FindComponentByClass<UHealthComponent>();
	if (!Health)
	{
		return;
	}
	bool bCritical = false;
	const float Damage = DamageModel->Compute(BaseDamage, Victim, bCritical);
	Health->ApplyDamage(Damage, GetOwner());
	if (UStatusEffectComponent* Effects = Victim->FindComponentByClass<UStatusEffectComponent>())
	{
		if (!OnHitEffect.Name.IsNone())
		{
			Effects->Apply(OnHitEffect);
		}
	}
	UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, HitEffect, HitLocation);
}
