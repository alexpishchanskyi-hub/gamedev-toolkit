#include "Characters/EnemyBase.h"
#include "AI/EnemyAIController.h"
#include "Combat/WeaponBase.h"
#include "Components/HealthComponent.h"
#include "Items/PickupBase.h"
#include "Items/ItemData.h"

AEnemyBase::AEnemyBase()
{
	Health = CreateDefaultSubobject<UHealthComponent>(TEXT("Health"));
	AIControllerClass = AEnemyAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
}

void AEnemyBase::BeginPlay()
{
	Super::BeginPlay();
	Health->OnDied.AddDynamic(this, &AEnemyBase::HandleDeath);
	HitFlashMaterial = GetMesh()->CreateDynamicMaterialInstance(0);
	if (WeaponClass)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.Instigator = this;
		Weapon = GetWorld()->SpawnActor<AWeaponBase>(WeaponClass, GetActorTransform(), Params);
		Weapon->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_r"));
	}
}

void AEnemyBase::HandleDeath(AActor* Killer)
{
	if (LootTable.Num() > 0)
	{
		UItemData* Drop = LootTable[FMath::RandRange(0, LootTable.Num() - 1)];
		APickupBase::SpawnFor(GetWorld(), Drop, GetActorLocation());
	}
	if (Weapon)
	{
		Weapon->Destroy();
	}
	SetLifeSpan(2.f);
}
